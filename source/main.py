#!/usr/bin/env python3
"""Minimal local LLM benchmark runner for LM Studio (interactive CLI)."""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from lmstudio import LMStudioClient
from models import ModelConfig, RunResult, load_models
from reporting import generate_blind_pack, save_raw, write_summary_csv
from sandboxes import SandboxTask, load_sandboxes

MODELS_PATH = Path("models.json")
SANDBOXES_PATH = Path("sandboxes")
RESULTS_PATH = Path("results")

MENU_OPTIONS = [
    ("1", "Select model / sandbox", "Pick a model, prompt variant, and sandbox (or all), then load via `lms` and run."),
    ("2", "Currently loaded model", "Run selected or all sandboxes against the model already loaded in LM Studio without calling `lms load`."),
    ("3", "Validate config (dry-run)", "Checks `models.json`, `sandboxes/` files, and context budget without connecting to LM Studio."),
    ("4", "List models & sandboxes", "Displays configured models (with tested status) and available test sandboxes."),
    ("m", "Show more", "Clears the terminal and displays all options with descriptions."),
    ("q", "Quit", "Exits the program."),
]


def clear_terminal() -> None:
    subprocess.run(["clear"], check=False)


def print_menu(full: bool = False) -> None:
    clear_terminal()
    print("=== llm-bench (LM Studio Benchmark) ===\n")
    print("Available options:")
    for key, title, desc in MENU_OPTIONS:
        if full:
            print(f"  [{key}] {title}\n      {desc}")
        else:
            print(f"  [{key}] {title}")
    print()


def _prompt(text: str) -> str:
    try:
        return input(text).strip()
    except EOFError:
        return "q"


def _pause() -> None:
    _prompt("\nPress Enter to continue...")


def _tested_models() -> set[str]:
    if not RESULTS_PATH.is_dir():
        return set()
    return {p.parent.name for p in RESULTS_PATH.glob("*/raw/*/*.md")}


def _pick_model(all_models: list[ModelConfig]) -> ModelConfig | None:
    tested = _tested_models()
    print("\nAvailable models:")
    for idx, m in enumerate(all_models, start=1):
        flag = "enabled" if m.enabled else "disabled"
        tested_tag = " [TESTED]" if m.name in tested else ""
        print(f"  [{idx}] {m.name} ({m.model_id}, ctx={m.ctx}, {flag}){tested_tag}")
    while True:
        choice = _prompt(f"Select model number [1-{len(all_models)}] (or 'm' = menu): ")
        if choice.lower() == "m":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(all_models):
            return all_models[int(choice) - 1]
        print("Invalid selection.")


def _pick_sandbox_name(tasks: list[SandboxTask]) -> str | None:
    names = sorted({t.sandbox for t in tasks})
    print("\nAvailable sandboxes:")
    print("  [0] All sandboxes")
    for idx, name in enumerate(names, start=1):
        print(f"  [{idx}] {name}")
    while True:
        choice = _prompt(f"Select sandbox number [0-{len(names)}] (or 'm' = menu): ")
        if choice.lower() == "m":
            return None
        if choice.isdigit():
            num = int(choice)
            if num == 0:
                return ""
            if 1 <= num <= len(names):
                return names[num - 1]
        print("Invalid selection.")


def _pick_variants() -> list[str] | None:
    print("\nPrompt variant:")
    print("  [1] all (goal + spec)")
    print("  [2] goal")
    print("  [3] spec")
    mapping = {"1": ["goal", "spec"], "2": ["goal"], "3": ["spec"]}
    while True:
        choice = _prompt("Select variant [1-3] (or 'm' = menu): ")
        if choice.lower() == "m":
            return None
        if choice in mapping:
            return mapping[choice]
        print("Invalid selection.")


def run_dry_run(base_url: str, all_models: list[ModelConfig], tasks: list[SandboxTask]) -> None:
    client = LMStudioClient(base_url)
    selected = [m for m in all_models if m.enabled]
    disabled = [m.name for m in all_models if not m.enabled]
    print(f"\nBase URL: {client.base_url}")
    print(f"lms path: {client.lms_bin} (exists={Path(client.lms_bin).exists()})")
    print(f"Selected models ({len(selected)}): {[m.name for m in selected]}")
    if disabled:
        print(f"Disabled models ({len(disabled)}): {disabled}")
    print(f"Tasks ({len(tasks)}):")
    for t in tasks:
        print(
            f"  - {t.sandbox} [{t.variant}] ({t.language}, {t.category}) "
            f"est_in={t.prompt_tokens_est} tok, files={t.context_files}"
        )
        for m in selected:
            out_budget = t.max_tokens if t.max_tokens is not None else m.max_tokens
            if t.prompt_tokens_est + out_budget > m.ctx:
                print(
                    f"    WARNING: {m.name} ctx={m.ctx} < "
                    f"est_in({t.prompt_tokens_est}) + max_tokens({out_budget})",
                    file=sys.stderr,
                )


def run_benchmark(
    base_url: str,
    cfg: ModelConfig,
    tasks: list[SandboxTask],
    auto_load: bool,
) -> None:
    client = LMStudioClient(base_url)
    run_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RESULTS_PATH / run_stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    csv_path = run_dir / "summary.csv"
    seed = int(time.time())

    results: list[RunResult] = []
    print(f"\n=== Model: {cfg.name} ({cfg.model_id}, ctx={cfg.ctx}) ===")
    if auto_load:
        print("Loading model via lms...")
        client.load_model(cfg)
    print("Running warmup...")
    client.warmup(cfg)

    for task in tasks:
        print(
            f"-> {task.sandbox} [{task.variant}] (est_in={task.prompt_tokens_est} tok)... ",
            end="",
            flush=True,
        )
        res = client.ask(cfg, task)
        results.append(res)
        save_raw(run_dir, res)
        write_summary_csv(csv_path, results)
        print(
            f"{res.status} | TTFT {res.ttft_s:.2f}s | total {res.total_s:.2f}s | "
            f"{res.tok_s:.2f} tok/s | think={res.think_tokens} ans={res.answer_tokens}"
        )

    generate_blind_pack(run_dir, results, SANDBOXES_PATH, seed)
    print(f"\nModel '{cfg.name}' tested! Results saved to: {run_dir}")


def main() -> int:
    print_menu()
    while True:
        choice = _prompt("Select option [1-4, m, q]: ").lower()
        if choice == "q":
            return 0
        if choice == "m":
            print_menu(full=True)
            continue

        if choice not in {"1", "2", "3", "4"}:
            print("Unknown option. Enter 1-4, 'm' (show more), or 'q' (quit).")
            continue

        base_url, all_models = load_models(MODELS_PATH)

        if choice in {"1", "2"}:
            model = _pick_model(all_models)
            if model is None:
                print_menu()
                continue
            variants = _pick_variants()
            if variants is None:
                print_menu()
                continue
            tasks = load_sandboxes(SANDBOXES_PATH, variants)
            sbox = _pick_sandbox_name(tasks)
            if sbox is None:
                print_menu()
                continue
            if sbox:
                tasks = [t for t in tasks if t.sandbox == sbox]
            run_benchmark(base_url, model, tasks, auto_load=(choice == "1"))
            _pause()
            print_menu()
        elif choice == "3":
            tasks = load_sandboxes(SANDBOXES_PATH, ["goal", "spec"])
            run_dry_run(base_url, all_models, tasks)
            _pause()
            print_menu()
        elif choice == "4":
            tasks = load_sandboxes(SANDBOXES_PATH, ["goal", "spec"])
            tested = _tested_models()
            print("\nModels in models.json:")
            for m in all_models:
                status = "ENABLED" if m.enabled else "disabled"
                tested_tag = " [TESTED]" if m.name in tested else ""
                print(f"  - {m.name} ({m.model_id}, ctx={m.ctx}) [{status}]{tested_tag}")
            print("\nSandboxes:")
            for name in sorted({t.sandbox for t in tasks}):
                print(f"  - {name}")
            _pause()
            print_menu()


if __name__ == "__main__":
    raise SystemExit(main())
