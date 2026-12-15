#!/usr/bin/env python3
"""Minimal local LLM benchmark runner for LM Studio (CLI entry point)."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from lmstudio import LMStudioClient
from models import RunResult, load_models
from reporting import generate_blind_pack, save_raw, write_summary_csv
from sandboxes import load_sandboxes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run local LLM benchmark against LM Studio.")
    parser.add_argument("--models", type=Path, default=Path("models.json"))
    parser.add_argument("--sandboxes", type=Path, default=Path("sandboxes"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--base-url", type=str, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--auto-load", action="store_true")
    parser.add_argument("--only-model", type=str, default=None)
    parser.add_argument("--only-sandbox", "--only-prompt", dest="only_sandbox", type=str, default=None)
    parser.add_argument("--variant", choices=["all", "goal", "spec"], default="all")
    parser.add_argument("--no-warmup", action="store_true")
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    base_url, all_models = load_models(args.models)
    if args.base_url:
        base_url = args.base_url

    if args.only_model:
        selected_models = [
            m for m in all_models if args.only_model in (m.name, m.model_id)
        ]
    else:
        selected_models = [m for m in all_models if m.enabled]

    if not selected_models:
        print("No matching models selected.", file=sys.stderr)
        return 1

    variants = ["goal", "spec"] if args.variant == "all" else [args.variant]
    all_tasks = load_sandboxes(args.sandboxes, variants)
    if args.only_sandbox:
        tasks = [
            t
            for t in all_tasks
            if t.sandbox == args.only_sandbox or t.sandbox.startswith(args.only_sandbox)
        ]
    else:
        tasks = all_tasks

    if not tasks:
        print("No matching sandbox tasks selected.", file=sys.stderr)
        return 1

    client = LMStudioClient(base_url)

    if args.dry_run:
        disabled = [m.name for m in all_models if not m.enabled]
        print(f"Base URL: {client.base_url}")
        print(f"lms path: {client.lms_bin} (exists={Path(client.lms_bin).exists()})")
        print(f"Selected models ({len(selected_models)}): {[m.name for m in selected_models]}")
        if disabled:
            print(f"Disabled models ({len(disabled)}): {disabled}")
        print(f"Tasks ({len(tasks)}):")
        for t in tasks:
            print(
                f"  - {t.sandbox} [{t.variant}] ({t.language}, {t.category}) "
                f"est_in={t.prompt_tokens_est} tok, files={t.context_files}"
            )
            for m in selected_models:
                out_budget = t.max_tokens if t.max_tokens is not None else m.max_tokens
                if t.prompt_tokens_est + out_budget > m.ctx:
                    print(
                        f"    WARNING: {m.name} ctx={m.ctx} < "
                        f"est_in({t.prompt_tokens_est}) + max_tokens({out_budget})",
                        file=sys.stderr,
                    )
        return 0

    run_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = args.out / run_stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir / "summary.csv"
    seed = args.seed if args.seed is not None else int(time.time())

    results: list[RunResult] = []
    for cfg in selected_models:
        print(f"\n=== Model: {cfg.name} ({cfg.model_id}, ctx={cfg.ctx}) ===")
        if args.auto_load:
            print("Loading model via lms...")
            client.load_model(cfg)
        if not args.no_warmup:
            print("Running warmup...")
            client.warmup(cfg)

        for task in tasks:
            print(f"-> {task.sandbox} [{task.variant}] (est_in={task.prompt_tokens_est} tok)... ", end="", flush=True)
            res = client.ask(cfg, task)
            results.append(res)
            save_raw(run_dir, res)
            write_summary_csv(csv_path, results)
            print(
                f"{res.status} | TTFT {res.ttft_s:.2f}s | total {res.total_s:.2f}s | "
                f"{res.tok_s:.2f} tok/s | think={res.think_tokens} ans={res.answer_tokens}"
            )

    generate_blind_pack(run_dir, results, args.sandboxes, seed)
    print(f"\nDone. Results saved to: {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
