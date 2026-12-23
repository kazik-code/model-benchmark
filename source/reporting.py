"""Result writers: summary.csv, raw/ outputs, and blind/ evaluation packs."""

import csv
import json
import random
import shutil
from dataclasses import asdict
from pathlib import Path

from config import SANDBOXES_DIR

CSV_FIELDS = [
    "model", "sandbox", "variant", "status", "diagnostic",
    "context_length", "max_context_length", "ttft_s", "total_s",
    "tok_s", "prompt_tokens_est", "think_tokens", "answer_tokens",
    "think_ratio", "error",
]


def write_summary_csv(csv_path, results):
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for r in results:
            writer.writerow(asdict(r))


def save_raw(run_dir, r):
    out_dir = run_dir / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {r.model} — {r.sandbox} ({r.variant})", "",
        f"- status: `{r.status}` | diagnostic: `{r.diagnostic}` | ctx: `{r.context_length}/{r.max_context_length}`",
        f"- timing: ttft=`{r.ttft_s:.3f}s` | total=`{r.total_s:.3f}s` | speed=`{r.tok_s:.2f} tok/s`",
        f"- tokens: est_in=`{r.prompt_tokens_est}`, think=`{r.think_tokens}`, answer=`{r.answer_tokens}`, think_ratio=`{r.think_ratio}`",
    ]
    if r.error:
        lines.append(f"- error: `{r.error}`")
    lines += ["", "## Answer", "", r.answer_text or "_(empty)_"]
    if r.think_text:
        lines += ["", "## Thinking", "", r.think_text]
    (out_dir / f"{r.sandbox}__{r.variant}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate_blind_pack(blind_root, results, seed, sandboxes_dir=SANDBOXES_DIR, key_path=None):
    blind_root = Path(blind_root)
    if blind_root.exists():
        shutil.rmtree(blind_root)
    blind_root.mkdir(parents=True, exist_ok=True)
    target_key = Path(key_path) if key_path is not None else blind_root.parent / f"{blind_root.name}_key.json"
    rng = random.Random(seed)

    grouped = {}
    for r in results:
        grouped.setdefault((r.sandbox, r.variant), []).append(r)

    key_map = {}
    for (sandbox, variant), group in sorted(grouped.items()):
        task_key = f"{sandbox}__{variant}"
        task_dir = blind_root / task_key
        task_dir.mkdir(parents=True, exist_ok=True)

        shuffled = list(group)
        rng.shuffle(shuffled)
        key_map[task_key] = {}

        for idx, r in enumerate(shuffled):
            label = f"Model_{chr(ord('A') + idx)}"
            (task_dir / f"{label}.md").write_text((r.answer_text or "_(empty answer)_") + "\n", encoding="utf-8")
            d = asdict(r)
            key_map[task_key][label] = {
                k: d[k]
                for k in (
                    "model", "status", "diagnostic", "context_length", "max_context_length",
                    "ttft_s", "total_s", "tok_s", "prompt_tokens_est",
                    "think_tokens", "answer_tokens", "think_ratio", "error",
                )
            }

        rubric = sandboxes_dir / sandbox / "rubric.md"
        if rubric.is_file():
            shutil.copy2(rubric, task_dir / "RUBRIC.md")

    target_key.parent.mkdir(parents=True, exist_ok=True)
    target_key.write_text(json.dumps(key_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target_key
