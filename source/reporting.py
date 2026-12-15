#!/usr/bin/env python3
"""Result writers: summary.csv, raw/ outputs, and blind/ evaluation packs."""

from __future__ import annotations

import csv
import json
import random
import shutil
from pathlib import Path
from typing import Any

from models import RunResult


def write_summary_csv(csv_path: Path, results: list[RunResult]) -> None:
    fieldnames = [
        "model",
        "sandbox",
        "variant",
        "status",
        "ttft_s",
        "total_s",
        "tok_s",
        "prompt_tokens_est",
        "think_tokens",
        "answer_tokens",
        "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "model": r.model,
                    "sandbox": r.sandbox,
                    "variant": r.variant,
                    "status": r.status,
                    "ttft_s": f"{r.ttft_s:.3f}",
                    "total_s": f"{r.total_s:.3f}",
                    "tok_s": f"{r.tok_s:.2f}",
                    "prompt_tokens_est": r.prompt_tokens_est,
                    "think_tokens": r.think_tokens,
                    "answer_tokens": r.answer_tokens,
                    "error": r.error,
                }
            )


def save_raw(run_dir: Path, r: RunResult) -> None:
    out_dir = run_dir / "raw" / r.model
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{r.sandbox}__{r.variant}.md"
    parts = [
        f"# {r.model} — {r.sandbox} ({r.variant})",
        "",
        f"- status: `{r.status}`",
        f"- ttft_s: `{r.ttft_s:.3f}`",
        f"- total_s: `{r.total_s:.3f}`",
        f"- tok_s: `{r.tok_s:.2f}`",
        f"- prompt_tokens_est: `{r.prompt_tokens_est}`",
        f"- think_tokens: `{r.think_tokens}`",
        f"- answer_tokens: `{r.answer_tokens}`",
    ]
    if r.error:
        parts.append(f"- error: `{r.error}`")
    parts.extend(["", "## Answer", "", r.answer_text or "_(empty)_"])
    if r.think_text:
        parts.extend(["", "## Thinking", "", r.think_text])
    out_file.write_text("\n".join(parts) + "\n", encoding="utf-8")


def generate_blind_pack(
    run_dir: Path, results: list[RunResult], sandboxes_dir: Path, seed: int
) -> None:
    blind_root = run_dir / "blind"
    blind_root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    grouped: dict[tuple[str, str], list[RunResult]] = {}
    for r in results:
        grouped.setdefault((r.sandbox, r.variant), []).append(r)

    key_map: dict[str, dict[str, Any]] = {}
    for (sandbox, variant), group in sorted(grouped.items()):
        task_key = f"{sandbox}__{variant}"
        task_dir = blind_root / task_key
        task_dir.mkdir(parents=True, exist_ok=True)

        shuffled = list(group)
        rng.shuffle(shuffled)
        key_map[task_key] = {}

        for idx, r in enumerate(shuffled):
            label = f"Model_{chr(ord('A') + idx)}"
            notice = ""
            if r.status != "stop":
                notice = f"> [STATUS: {r.status.upper()}]\n\n"
            body = r.answer_text or "_(empty answer)_"
            (task_dir / f"{label}.md").write_text(notice + body + "\n", encoding="utf-8")
            key_map[task_key][label] = {
                "model": r.model,
                "status": r.status,
                "ttft_s": r.ttft_s,
                "total_s": r.total_s,
                "tok_s": r.tok_s,
                "think_tokens": r.think_tokens,
                "answer_tokens": r.answer_tokens,
            }

        rubric_src = sandboxes_dir / sandbox / "rubric.md"
        if rubric_src.is_file():
            shutil.copy2(rubric_src, task_dir / "RUBRIC.md")

    (blind_root / "key.json").write_text(
        json.dumps(key_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
