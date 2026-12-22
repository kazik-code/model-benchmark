#!/usr/bin/env python3
"""Config-driven non-interactive batch runner for llm-bench."""

import json
import sys
from datetime import datetime
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from config import CTX, RESULTS_DIR, TIMEOUT_S
from lmstudio import LMStudioClient
from reporting import generate_combined_blind_pack, save_raw, write_summary_csv
from sandboxes import load_sandboxes

CONFIG_PATH = SOURCE_DIR / "batch_config.json"


def _make_run_dir(out_root: Path, model_id: str, run_tag: str) -> Path:
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    safe_model = model_id.replace("/", "__")
    return out_root / safe_model / f"{run_tag}_{stamp}"


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    client = LMStudioClient()

    info = client.get_model_info()
    llm_models = {mid: meta for mid, meta in info.items() if meta.get("type") in {"llm", "vlm"}}

    if cfg.get("check_only", False):
        print(f"LM Studio reachable. Found {len(llm_models)} LLM/VLM models:", flush=True)
        for mid, meta in sorted(llm_models.items()):
            print(
                f"  - {mid} | state={meta['state']} | arch={meta['arch']} | "
                f"quant={meta['quantization']} | max_ctx={meta['max_context_length']} | "
                f"loaded_ctx={meta['loaded_context_length']}",
                flush=True,
            )
        return 0

    models = cfg.get("models") or sorted(llm_models.keys())

    if cfg.get("probe_no_think", False):
        print(f"=== Probing no-thinking methods for {models} ===", flush=True)
        for model_id in models:
            print(f"\nModel: {model_id}", flush=True)
            winner, probe_rows = client.probe_no_think(model_id, ctx=int(cfg.get("probe_ctx") or 4096))
            for r in probe_rows:
                print(
                    f"  - {r['method']:22s} | ok={str(r['ok']):5s} | status={r['status']:7s} | "
                    f"think={r['think_tokens']:3d} | ans={r['answer_tokens']:3d} | "
                    f"t={r['total_s']:4.1f}s | ans={r['answer_preview']!r} | err={r['error']!r}",
                    flush=True,
                )
            print(f"  => WINNER: {winner}", flush=True)
        return 0

    model_sandboxes = cfg.get("model_sandboxes") or {}
    variants = cfg.get("variants") or ["goal", "spec"]
    ctx = int(cfg.get("ctx") or CTX)
    timeout_s = float(cfg.get("timeout_s") or TIMEOUT_S)
    run_tag = str(cfg.get("run_tag") or "bench_v2")
    seed = int(cfg.get("seed") or 20261221)
    out_root = Path(cfg.get("output_dir") or str(RESULTS_DIR))
    disable_thinking = bool(cfg.get("disable_thinking", False))
    no_think_method = str(cfg.get("no_think_method") or "openai_kwargs")
    is_dedicated_dir = out_root.resolve() != RESULTS_DIR.resolve()

    all_tasks = load_sandboxes(variants)
    schedule = []
    for model_id in models:
        allowed = model_sandboxes.get(model_id)
        if allowed:
            allowed_set = set(allowed)
            mtasks = [t for t in all_tasks if t.sandbox in allowed_set]
        else:
            mtasks = list(all_tasks)
        schedule.append((model_id, mtasks))
    total_scheduled = sum(len(mt) for _, mt in schedule)

    print(f"=== Starting batch '{run_tag}' (out={out_root}) ===", flush=True)
    print(f"Models ({len(models)}): {models}", flush=True)
    print(
        f"Total scheduled runs: {total_scheduled} (ctx={ctx}, timeout_s={timeout_s:.0f}s, "
        f"disable_thinking={disable_thinking}, method={no_think_method if disable_thinking else 'default'})",
        flush=True,
    )

    all_results = []
    runs_meta = []

    summary_csv_path = out_root / ("summary.csv" if is_dedicated_dir else f"{run_tag}_summary.csv")
    runs_json_path = out_root / ("runs.json" if is_dedicated_dir else f"{run_tag}_runs.json")
    blind_dir = out_root / ("blind" if is_dedicated_dir else f"blind_{run_tag}")

    for m_idx, (model_id, tasks) in enumerate(schedule, start=1):
        run_dir = _make_run_dir(out_root, model_id, run_tag)
        run_dir.mkdir(parents=True, exist_ok=True)
        csv_path = run_dir / "summary.csv"
        model_results = []

        print(f"\n[{m_idx}/{len(models)}] === Model: {model_id} ({len(tasks)} tasks) ===", flush=True)
        try:
            loaded_ctx, max_ctx = client.load_model(model_id, ctx=ctx)
            print(f"  Loaded with context_length={loaded_ctx} (max_ctx={max_ctx}). Running warmup...", flush=True)
            try:
                client.warmup(model_id)
                print("  Warmup OK.", flush=True)
            except Exception as exc:
                print(f"  Warmup warning (continuing): {exc}", flush=True)

            for t_idx, task in enumerate(tasks, start=1):
                print(
                    f"  [{t_idx}/{len(tasks)}] {task.sandbox} [{task.variant}] (~{task.prompt_tokens_est} tok) ...",
                    flush=True,
                )
                res = client.ask(
                    model_id,
                    task,
                    timeout_s=timeout_s,
                    status_prefix="",
                    loaded_ctx=loaded_ctx,
                    max_ctx=max_ctx,
                    disable_thinking=disable_thinking,
                    no_think_method=no_think_method,
                )
                model_results.append(res)
                all_results.append(res)
                save_raw(run_dir, res)
                write_summary_csv(csv_path, model_results)
                runs_meta.append({
                    "model": res.model,
                    "thinking_mode": "off" if disable_thinking else "on",
                    "no_think_method": no_think_method if disable_thinking else "",
                    "sandbox": res.sandbox,
                    "variant": res.variant,
                    "status": res.status,
                    "diagnostic": res.diagnostic,
                    "context_length": res.context_length,
                    "max_context_length": res.max_context_length,
                    "ttft_s": res.ttft_s,
                    "total_s": res.total_s,
                    "tok_s": res.tok_s,
                    "prompt_tokens_est": res.prompt_tokens_est,
                    "think_tokens": res.think_tokens,
                    "answer_tokens": res.answer_tokens,
                    "think_ratio": res.think_ratio,
                    "think_chars": len(res.think_text),
                    "answer_chars": len(res.answer_text),
                    "error": res.error,
                    "raw_path": str((run_dir / "raw" / f"{res.sandbox}__{res.variant}.md").as_posix()),
                })
                print(
                    f"    -> status={res.status} | diag={res.diagnostic} | "
                    f"ttft={res.ttft_s:.1f}s | total={res.total_s:.1f}s | "
                    f"{res.tok_s:.1f} tok/s | think={res.think_tokens} | ans={res.answer_tokens}",
                    flush=True,
                )
        except Exception as exc:
            print(f"  ERROR on model {model_id}: {exc}", flush=True)
        finally:
            print("  Unloading models from RAM...", flush=True)
            client.unload_all()

        if all_results:
            out_root.mkdir(parents=True, exist_ok=True)
            write_summary_csv(summary_csv_path, all_results)
            runs_json_path.write_text(
                json.dumps(runs_meta, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    if all_results:
        generate_combined_blind_pack(all_results, blind_dir, seed=seed)
        print(f"\n=== Batch complete: {len(all_results)} total runs saved ===", flush=True)
        print(f"Summary CSV: {summary_csv_path}", flush=True)
        print(f"Blind pack:  {blind_dir}", flush=True)
        return 0

    print("\nNo results collected.", file=sys.stderr, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
