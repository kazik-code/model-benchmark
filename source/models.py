#!/usr/bin/env python3
"""Data models and model configuration loader for llm-bench."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ModelConfig:
    """Configuration for a single benchmarked model."""

    name: str
    model_id: str
    ctx: int
    thinking: bool
    timeout_s: int
    max_tokens: int
    temperature: float
    enabled: bool = True
    extra_body: dict[str, Any] = field(default_factory=dict)


@dataclass
class SandboxTask:
    """Single prompt task loaded from a sandbox directory."""

    sandbox: str
    variant: str
    language: str
    category: str
    system_prompt: str
    user_prompt: str
    context_files: list[str]
    max_tokens: int | None
    prompt_tokens_est: int


@dataclass
class RunResult:
    """Measured metrics and outputs for one (model, sandbox, variant) run."""

    model: str
    sandbox: str
    variant: str
    ttft_s: float
    total_s: float
    tok_s: float
    prompt_tokens_est: int
    think_tokens: int
    answer_tokens: int
    think_text: str
    answer_text: str
    status: str
    error: str = ""


def load_models(path: Path) -> tuple[str, list[ModelConfig]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    defaults = raw.get("defaults", {})
    base_url = str(defaults.get("base_url", "http://127.0.0.1:1234/v1"))
    models: list[ModelConfig] = []
    for item in raw.get("models", []):
        models.append(
            ModelConfig(
                name=item["name"],
                model_id=item["model_id"],
                ctx=int(item.get("ctx", defaults.get("ctx", 16384))),
                thinking=bool(item.get("thinking", True)),
                timeout_s=int(item.get("timeout_s", defaults.get("timeout_s", 180))),
                max_tokens=int(item.get("max_tokens", defaults.get("max_tokens", 3072))),
                temperature=float(item.get("temperature", defaults.get("temperature", 0.2))),
                enabled=bool(item.get("enabled", True)),
                extra_body=dict(item.get("extra_body", {})),
            )
        )
    return base_url, models
