#!/usr/bin/env python3
"""Unified local LLM benchmark runner for LM Studio (interactive CLI & flags)."""

import argparse
import csv
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

from config import CTX, RESULTS_DIR, SANDBOXES_DIR, TIMEOUT_S
from lmstudio import LMStudioClient
from reporting import generate_blind_pack, save_raw, write_summary_csv
from sandboxes import load_sandboxes

MENU_OPTIONS = [
    (
        "1",
        "Select model(s) / sandbox",
        "Pick one LM Studio model (or all) and sandbox (or all), load via `lms`, and run.",
    ),
    (
        "2",
        "List models & sandboxes",
        "Shows available/loaded LM Studio models (with tested status) and sandboxes.",
    ),
    ("m", "Show more", "Clears the terminal and displays all options with descriptions."),
    ("q", "Quit", "Exits the program."),
]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="model-benchmark",
        description="Local LLM benchmark runner for LM Studio (interactive when run without flags).",
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--all",
        action="store_true",
        help="Run all available LM Studio LLM/VLM models non-interactively.",
    )
    target.add_argument(
        "--models",
        nargs="+",
        default=None,
        metavar="MODEL_ID",
        help="Run specific LM Studio model ID(s) non-interactively.",
    )
    parser.add_argument(
        "--sandboxes",
        nargs="+",
        default=None,
        metavar="SANDBOX",
        help="Limit run to specific sandbox name(s) (default: all).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(TIMEOUT_S),
        help=f"Per-task timeout in seconds (default: {TIMEOUT_S}).",
    )
    parser.add_argument(
        "--ctx",
        type=int,
        default=CTX,
        help=f"Required context length passed to `lms load` (default: {CTX}).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Deterministic shuffle seed for blind/ (default: current timestamp).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available LM Studio models and sandboxes, then exit.",
    )
    return parser.parse_args(argv)


def print_menu(full=False):
    print("\033[2J\033[H", end="", flush=True)
    print(f"=== llm-bench (LM Studio Benchmark, ctx={CTX}) ===\n")
    print("Available options:")
    for key, title, desc in MENU_OPTIONS:
        print(f"  [{key}] {title}\n      {desc}" if full else f"  [{key}] {title}")
    print()


def _prompt(text):
    try:
        return input(text).strip()
    except EOFError:
        return "q"


def _pause():
    _prompt("\nPress Enter to continue...")


def _tested_models(results_dir=RESULTS_DIR):
    results_dir = Path(results_dir)
    if not results_dir.is_dir():
        return set()
    tested = set()
    for csv_path in results_dir.rglob("summary.csv"):
        try:
            with csv_path.open(encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames or "model" not in reader.fieldnames:
                    continue
                for row in reader:
                    mid = (row.get("model") or "").strip()
                    if mid:
                        tested.add(mid)
        except OSError:
            continue
    return tested


def _pick(heading, labels, allow_all=False):
    print(f"\n{heading}:")
    if allow_all:
        print("  [0] All")
    for idx, label in enumerate(labels, start=1):
        print(f"  [{idx}] {label}")
    lo = 0 if allow_all else 1
    while True:
        raw = _prompt(f"Select [{lo}-{len(labels)}] (or 'm' = menu): ").lower()
        if raw == "m":
            return None
        if raw.isdigit() and lo <= int(raw) <= len(labels):
            return int(raw)
        print("Invalid selection.")


def _model_labels(models, loaded, tested):
    out = []
    for mid in models:
        is_tested = mid in tested or mid.replace("/", "__") in tested
        tags = [t for cond, t in ((mid in loaded, "LOADED"), (is_tested, "TESTED")) if cond]
        out.append(f"{mid} [{' | '.join(tags)}]" if tags else mid)
    return out


def _pick_timeout_s():
    default_min = TIMEOUT_S / 60.0
    while True:
        raw = _prompt(f"\nTimeout in minutes (> 0, Enter = {default_min:g} min, or 'm' = menu): ")
        if raw.lower() == "m":
            return None
        if not raw:
            return float(TIMEOUT_S)
        try:
            minutes = float(raw.replace(",", "."))
        except ValueError:
            print("Invalid number. Enter a positive number (e.g. 5 or 2.5).")
            continue
        if not math.isfinite(minutes) or minutes <= 0:
            print("Timeout must be greater than 0.")
            continue
        return minutes * 60.0


def _available_variants(sandboxes_dir=SANDBOXES_DIR):
    seen = []
    for scenario_path in sorted(Path(sandboxes_dir).glob("*/scenario.json")):
        meta = json.loads(scenario_path.read_text(encoding="utf-8"))
        for v in meta.get("variants") or ["goal"]:
            if v not in seen:
                seen.append(v)
    return seen or ["goal"]


def _available_sandboxes(sandboxes_dir=SANDBOXES_DIR):
    sandboxes_dir = Path(sandboxes_dir)
    if not sandboxes_dir.is_dir():
        return []
    return sorted(d.name for d in sandboxes_dir.iterdir() if d.is_dir())


def run_models(
    client,
    model_ids,
    tasks,
    variants,
    timeout_s=TIMEOUT_S,
    ctx=CTX,
    seed=None,
    results_dir=RESULTS_DIR,
) -> int:
    model_ids = list(model_ids)
    if not model_ids:
        print("No models selected.", file=sys.stderr)
        return 1
    if not tasks:
        print("No tasks selected.", file=sys.stderr)
        return 1

    results_dir = Path(results_dir)
    seed = int(time.time()) if seed is None else int(seed)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    is_multi = len(model_ids) > 1

    if is_multi:
        out_dir = results_dir / f"all_{stamp}"
    else:
        variant_tag = variants[0] if len(variants) == 1 else "all"
        safe_model = model_ids[0].replace("/", "__")
        out_dir = results_dir / safe_model / f"{variant_tag}_{stamp}"

    out_dir.mkdir(parents=True, exist_ok=True)
    combined_csv = out_dir / "summary.csv"
    use_tty = sys.stdout.isatty()

    all_results = []
    interrupted = False

    print(f"\n=== Running {len(model_ids)} model(s) x {len(tasks)} task(s) (ctx={ctx}, timeout={timeout_s:.0f}s) ===")

    for m_idx, model_id in enumerate(model_ids, start=1):
        safe_model = model_id.replace("/", "__")
        model_dir = (out_dir / safe_model) if is_multi else out_dir
        model_dir.mkdir(parents=True, exist_ok=True)
        model_csv = model_dir / "summary.csv"
        model_results = []

        print(f"\n[{m_idx}/{len(model_ids)}] === Model: {model_id} ===")
        try:
            print("Loading model via lms...")
            loaded_ctx, max_ctx = client.load_model(model_id, ctx=ctx)
            print(f"Loaded with context_length={loaded_ctx} (max_ctx={max_ctx}). Running warmup...")
            try:
                client.warmup(model_id)
            except Exception as exc:
                print(f"Warmup warning (continuing): {exc}", file=sys.stderr)

            for t_idx, task in enumerate(tasks, start=1):
                prefix = f"[{t_idx}/{len(tasks)}] -> {task.sandbox} [{task.variant}] (~{task.prompt_tokens_est} tok) | "
                if not use_tty:
                    print(f"{prefix}running...", flush=True)
                res = client.ask(
                    model_id,
                    task,
                    timeout_s=timeout_s,
                    status_prefix=prefix if use_tty else "",
                    loaded_ctx=loaded_ctx,
                    max_ctx=max_ctx,
                )
                model_results.append(res)
                all_results.append(res)
                save_raw(model_dir, res)
                write_summary_csv(model_csv, model_results)
                line = (
                    f"{prefix}{res.status} | diag={res.diagnostic} | TTFT {res.ttft_s:.2f}s | "
                    f"total {res.total_s:.2f}s | {res.tok_s:.2f} tok/s | "
                    f"think={res.think_tokens} ans={res.answer_tokens}"
                )
                if use_tty:
                    print(f"\r{line}\033[K", flush=True)
                else:
                    print(line, flush=True)
        except KeyboardInterrupt:
            print("\nBenchmark interrupted by user.", flush=True)
            interrupted = True
        except Exception as exc:
            print(f"\nModel '{model_id}' failed: {exc}", file=sys.stderr, flush=True)
        finally:
            print("Unloading model from RAM...", flush=True)
            client.unload_all()
            if is_multi and all_results:
                write_summary_csv(combined_csv, all_results)

        if interrupted:
            break

    if all_results:
        if is_multi:
            write_summary_csv(combined_csv, all_results)
        key_path = generate_blind_pack(out_dir / "blind", all_results, seed=seed)
        label = "Partial results" if interrupted else "Results"
        print(f"\n{label} saved to: {out_dir}")
        print(f"Summary CSV: {combined_csv}")
        print(f"Blind pack:  {out_dir / 'blind'}")
        print(f"Blind key:   {key_path}")
        return 0

    print("\nNo results collected.", file=sys.stderr)
    return 1


def _resolve_models(args, available):
    if args.models is not None:
        missing = [m for m in args.models if m not in available]
        if missing:
            print(f"Unknown model(s): {', '.join(missing)}", file=sys.stderr)
            print("Available models:", file=sys.stderr)
            for m in sorted(available):
                print(f"  - {m}", file=sys.stderr)
            return None, 2
        return list(args.models), 0
    if args.all:
        if not available:
            print("No LLM/VLM models found in LM Studio.", file=sys.stderr)
            return None, 1
        return sorted(available), 0
    return None, 2


def run_cli(args, client) -> int:
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        print("--timeout must be a positive number.", file=sys.stderr)
        return 2
    if args.ctx <= 0:
        print("--ctx must be a positive integer.", file=sys.stderr)
        return 2

    if args.list:
        try:
            info = client.get_model_info()
        except Exception as exc:
            print(f"Failed to query LM Studio: {exc}", file=sys.stderr)
            return 1
        tested = _tested_models()
        llm_models = {mid: meta for mid, meta in info.items() if meta.get("type") in {"llm", "vlm"}}
        print(f"Available LM Studio models ({len(llm_models)}):")
        for mid in sorted(llm_models):
            meta = llm_models[mid]
            tags = []
            if meta.get("state") == "loaded":
                tags.append("LOADED")
            if mid in tested or mid.replace("/", "__") in tested:
                tags.append("TESTED")
            tag_str = f" [{' | '.join(tags)}]" if tags else ""
            print(
                f"  - {mid}{tag_str} | arch={meta.get('arch', '')} | "
                f"quant={meta.get('quantization', '')} | max_ctx={meta.get('max_context_length', 0)}"
            )
        sandboxes = _available_sandboxes()
        print(f"\nSandboxes ({len(sandboxes)}):")
        for name in sandboxes:
            print(f"  - {name}")
        return 0

    try:
        available, _ = client.list_models()
    except Exception as exc:
        print(f"Failed to query LM Studio: {exc}", file=sys.stderr)
        return 1

    model_ids, code = _resolve_models(args, available)
    if model_ids is None:
        return code

    variants = _available_variants()
    tasks = load_sandboxes(variants)
    if args.sandboxes is not None:
        valid_names = sorted({t.sandbox for t in tasks})
        missing = [s for s in args.sandboxes if s not in valid_names]
        if missing:
            print(f"Unknown sandbox(es): {', '.join(missing)}", file=sys.stderr)
            print(f"Available sandboxes: {', '.join(valid_names)}", file=sys.stderr)
            return 2
        allowed_set = set(args.sandboxes)
        tasks = [t for t in tasks if t.sandbox in allowed_set]

    return run_models(
        client,
        model_ids,
        tasks,
        variants,
        timeout_s=args.timeout,
        ctx=args.ctx,
        seed=args.seed,
    )


def _run_flow(client, model_ids):
    avail_variants = _available_variants()
    if len(avail_variants) <= 1:
        variants = avail_variants or ["goal"]
    else:
        labels = [f"all ({' + '.join(avail_variants)})", *avail_variants]
        v_idx = _pick("Prompt variant", labels)
        if v_idx is None:
            return
        variants = avail_variants if v_idx == 1 else [avail_variants[v_idx - 2]]
    tasks = load_sandboxes(variants)
    names = sorted({t.sandbox for t in tasks})
    s_idx = _pick("Available sandboxes", names, allow_all=True)
    if s_idx is None:
        return
    if s_idx > 0:
        tasks = [t for t in tasks if t.sandbox == names[s_idx - 1]]
    timeout_s = _pick_timeout_s()
    if timeout_s is None:
        return
    run_models(client, model_ids, tasks, variants, timeout_s=timeout_s)
    _pause()


def run_interactive(client) -> int:
    print_menu()
    while True:
        choice = _prompt("Select option [1-2, m, q]: ").lower()
        if choice == "q":
            return 0
        if choice == "m":
            print_menu(full=True)
            continue
        if choice not in {"1", "2"}:
            print("Unknown option. Enter 1-2, 'm' (show more), or 'q' (quit).")
            continue

        try:
            available, loaded = client.list_models()
        except Exception as exc:
            print(f"\nFailed to query LM Studio: {exc}", file=sys.stderr)
            _pause()
            print_menu()
            continue

        tested = _tested_models()
        if choice == "1":
            if not available:
                print("\nNo LLM models found in LM Studio.")
                _pause()
            else:
                idx = _pick("Available LM Studio models", _model_labels(available, loaded, tested), allow_all=True)
                if idx is not None:
                    selected = available if idx == 0 else [available[idx - 1]]
                    _run_flow(client, selected)
        elif choice == "2":
            print("\nAvailable LM Studio models:")
            for label in _model_labels(available, loaded, tested):
                print(f"  - {label}")
            print("\nSandboxes:")
            for p in _available_sandboxes():
                print(f"  - {p}")
            _pause()

        print_menu()


def main(argv=None) -> int:
    args = parse_args(argv)
    client = LMStudioClient()
    if args.all or args.models is not None or args.list:
        return run_cli(args, client)
    return run_interactive(client)


if __name__ == "__main__":
    raise SystemExit(main())
