"""Sandbox loader and prompt assembler (rubric.md is never read)."""

import json
from pathlib import Path

from config import SANDBOXES_DIR, Task

SYSTEM_PROMPTS = {
    "pl": (
        "Odpowiadaj zwięźle i konkretnie. Najpierw podaj jedną rekomendację lub diagnozę, "
        "potem minimalny kod lub dokładne kroki, bez zbędnej listy alternatyw."
    ),
    "en": (
        "Answer concisely and directly. Start with one clear recommendation or diagnosis, "
        "followed by minimal code or exact steps, without unnecessary lists of alternatives."
    ),
}

DAILY_SYSTEM_PROMPTS = {
    "pl": "Odpowiadaj po polsku, zwięźle, naturalnie i konkretnie, ściśle trzymając się polecenia i podanych faktów.",
    "en": "Answer concisely, naturally, and directly, strictly following the user's instructions and provided facts.",
}

FENCE_HINTS = {
    ".c": "c", ".h": "c", ".cpp": "cpp", ".hpp": "cpp",
    ".py": "python", ".json": "json", ".md": "markdown", ".txt": "text",
}


def load_sandboxes(variants, sandboxes_dir=SANDBOXES_DIR):
    tasks = []
    for sbox_dir in sorted(p for p in sandboxes_dir.iterdir() if p.is_dir()):
        meta = json.loads((sbox_dir / "scenario.json").read_text(encoding="utf-8"))
        lang = meta["language"]
        default_map = DAILY_SYSTEM_PROMPTS if str(meta.get("category", "")).startswith("daily-") else SYSTEM_PROMPTS
        sys_prompt = meta.get("system_prompt") or default_map[lang]

        ctx_dir = sbox_dir / "context"
        rel_files = (
            [Path(r) for r in meta["context_files"]]
            if "context_files" in meta
            else sorted(p.relative_to(ctx_dir) for p in ctx_dir.rglob("*") if p.is_file() and p.name != ".DS_Store")
        )

        blocks = []
        for rel in rel_files:
            text = (ctx_dir / rel).read_text(encoding="utf-8").rstrip()
            hint = "cmake" if rel.name == "CMakeLists.txt" else FENCE_HINTS.get(rel.suffix.lower(), "text")
            blocks.append(f"### File: `{rel.as_posix()}`\n```{hint}\n{text}\n```")
        context = "\n\n".join(blocks)

        allowed_variants = meta.get("variants")
        selected = [v for v in variants if allowed_variants is None or v in allowed_variants]

        for variant in selected:
            prompt_path = sbox_dir / f"{variant}.md"
            if not prompt_path.is_file():
                continue
            prompt = prompt_path.read_text(encoding="utf-8").strip()
            user_prompt = f"{prompt}\n\n---\n\n{context}" if context else prompt
            tasks.append(
                Task(
                    sandbox=sbox_dir.name,
                    variant=variant,
                    system_prompt=sys_prompt,
                    user_prompt=user_prompt,
                    prompt_tokens_est=int(len(sys_prompt + user_prompt) / 3.5),
                )
            )
    return tasks
