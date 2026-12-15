#!/usr/bin/env python3
"""Sandbox loader and prompt assembler."""

from __future__ import annotations

import json
from pathlib import Path

from models import SandboxTask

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

CODE_FENCE_HINTS = {
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".hh": "cpp",
    ".cmake": "cmake",
    ".py": "python",
    ".json": "json",
    ".md": "markdown",
    ".txt": "text",
}


def _fence_lang(rel_path: Path) -> str:
    if rel_path.name == "CMakeLists.txt":
        return "cmake"
    return CODE_FENCE_HINTS.get(rel_path.suffix.lower(), "text")


def load_sandboxes(sandboxes_dir: Path, variants: list[str]) -> list[SandboxTask]:
    tasks: list[SandboxTask] = []
    if not sandboxes_dir.is_dir():
        raise FileNotFoundError(f"Sandboxes directory not found: {sandboxes_dir}")

    for sbox_dir in sorted(p for p in sandboxes_dir.iterdir() if p.is_dir()):
        meta_path = sbox_dir / "scenario.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"Missing scenario.json in {sbox_dir}")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

        language = meta["language"]
        category = meta.get("category", "general")
        system_prompt = meta.get("system_prompt") or SYSTEM_PROMPTS[language]
        max_tokens = meta.get("max_tokens")

        ctx_dir = sbox_dir / "context"
        if not ctx_dir.is_dir():
            raise FileNotFoundError(f"Missing context/ directory in {sbox_dir}")

        if "context_files" in meta:
            rel_files = [Path(rel) for rel in meta["context_files"]]
        else:
            rel_files = sorted(
                p.relative_to(ctx_dir)
                for p in ctx_dir.rglob("*")
                if p.is_file() and p.name != ".DS_Store"
            )

        context_blocks: list[str] = []
        context_names: list[str] = []
        for rel in rel_files:
            fpath = ctx_dir / rel
            if not fpath.is_file():
                raise FileNotFoundError(f"Missing context file: {fpath}")
            content = fpath.read_text(encoding="utf-8")
            lang_hint = _fence_lang(rel)
            rel_posix = rel.as_posix()
            context_names.append(rel_posix)
            context_blocks.append(f"### File: `{rel_posix}`\n```{lang_hint}\n{content.rstrip()}\n```")

        context_section = "\n\n".join(context_blocks)

        for variant in variants:
            prompt_path = sbox_dir / f"{variant}.md"
            if not prompt_path.is_file():
                raise FileNotFoundError(f"Missing {variant}.md in {sbox_dir}")
            prompt_text = prompt_path.read_text(encoding="utf-8").strip()
            user_prompt = f"{prompt_text}\n\n---\n\n{context_section}" if context_section else prompt_text
            est_tokens = int(len(system_prompt + user_prompt) / 3.5)
            tasks.append(
                SandboxTask(
                    sandbox=sbox_dir.name,
                    variant=variant,
                    language=language,
                    category=category,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    context_files=context_names,
                    max_tokens=int(max_tokens) if max_tokens is not None else None,
                    prompt_tokens_est=est_tokens,
                )
            )
    return tasks
