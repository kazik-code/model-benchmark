#!/usr/bin/env python3
"""Minimal local LLM benchmark runner for LM Studio (interactive CLI)."""

import math
import sys
import time
from datetime import datetime

from config import CTX, RESULTS_DIR, SANDBOXES_DIR, TIMEOUT_S
from lmstudio import LMStudioClient
from reporting import generate_blind_pack, save_raw, write_summary_csv
from sandboxes import load_sandboxes

MENU_OPTIONS = [
    ("1", "Select model / sandbox", "Pick an available LM Studio model, variant, and sandbox (or all), load via `lms`, and run."),
    ("2", "List models & sandboxes", "Shows available/loaded LM Studio models (with tested status) and sandboxes."),
    ("m", "Show more", "Clears the terminal and displays all options with descriptions."),
    ("q", "Quit", "Exits the program."),
]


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


def _tested_models():
    if not RESULTS_DIR.is_dir():
        return set()
    return {p.parent.parent.parent.name for p in RESULTS_DIR.glob("*/*/raw/*.md")}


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
        tags = [t for cond, t in ((mid in loaded, "LOADED"), (mid in tested, "TESTED")) if cond]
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


def _make_run_dir(model_id, variants):
    variant_tag = variants[0] if len(variants) == 1 else "all"
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    safe_model = model_id.replace("/", "__")
    return RESULTS_DIR / safe_model / f"{variant_tag}_{stamp}"


def run_benchmark(client, model_id, tasks, variants, timeout_s):
    run_dir = _make_run_dir(model_id, variants)
    run_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir / "summary.csv"

    print(f"\n=== Model: {model_id} (ctx={CTX}, timeout={timeout_s:.0f}s) ===")
    results = []
    try:
        print("Loading model via lms...")
        client.load_model(model_id)
        print("Running warmup...")
        client.warmup(model_id)

        for task in tasks:
            prefix = f"-> {task.sandbox} [{task.variant}] (~{task.prompt_tokens_est} tok) | "
            res = client.ask(model_id, task, timeout_s=timeout_s, status_prefix=prefix)
            results.append(res)
            save_raw(run_dir, res)
            write_summary_csv(csv_path, results)
            print(f"\r{prefix}{res.status} | TTFT {res.ttft_s:.2f}s | total {res.total_s:.2f}s | {res.tok_s:.2f} tok/s | think={res.think_tokens} ans={res.answer_tokens}\033[K")

        generate_blind_pack(run_dir, results, seed=int(time.time()))
        print(f"\nModel '{model_id}' tested! Results saved to: {run_dir}")
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
        if results:
            generate_blind_pack(run_dir, results, seed=int(time.time()))
            print(f"Partial results saved to: {run_dir}")
    except Exception as exc:
        print(f"\nBenchmark failed: {exc}", file=sys.stderr)
        if results:
            generate_blind_pack(run_dir, results, seed=int(time.time()))
            print(f"Partial results saved to: {run_dir}")
    finally:
        print("Unloading model from RAM...")
        client.unload_all()


def _run_flow(client, model_id):
    variant_map = {1: ["goal", "spec"], 2: ["goal"], 3: ["spec"]}
    v_idx = _pick("Prompt variant", ["all (goal + spec)", "goal", "spec"])
    if v_idx is None:
        return
    variants = variant_map[v_idx]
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
    run_benchmark(client, model_id, tasks, variants, timeout_s=timeout_s)
    _pause()


def main():
    client = LMStudioClient()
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
                idx = _pick("Available LM Studio models", _model_labels(available, loaded, tested))
                if idx is not None:
                    _run_flow(client, available[idx - 1])
        elif choice == "2":
            print("\nAvailable LM Studio models:")
            for label in _model_labels(available, loaded, tested):
                print(f"  - {label}")
            print("\nSandboxes:")
            for p in sorted(d.name for d in SANDBOXES_DIR.iterdir() if d.is_dir()):
                print(f"  - {p}")
            _pause()

        print_menu()


if __name__ == "__main__":
    raise SystemExit(main())
