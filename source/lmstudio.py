"""LM Studio HTTP + `lms` CLI client and reasoning/stream parser."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from models import ModelConfig, RunResult, SandboxTask

THINK_BLOCK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL)


def split_think_tags(text: str) -> tuple[str, str]:
    """Separate <think>...</think> (including unclosed <think>) from final answer."""
    thinks: list[str] = []

    def _collect(match: re.Match[str]) -> str:
        thinks.append(match.group(1).strip())
        return ""

    cleaned = THINK_BLOCK_RE.sub(_collect, text)
    if "<think>" in cleaned:
        before, after = cleaned.split("<think>", 1)
        if after.strip():
            thinks.append(after.strip())
        cleaned = before
    return "\n\n".join(t for t in thinks if t), cleaned.strip()


def _compute_token_counts(
    usage: dict[str, Any],
    reasoning_chunks: int,
    content_chunks: int,
    raw_reasoning: str,
    inline_think: str,
    answer_text: str,
) -> tuple[int, int]:
    comp_tokens = int(usage.get("completion_tokens") or 0)
    details = usage.get("completion_tokens_details") or {}
    reported_reasoning = details.get("reasoning_tokens")

    if comp_tokens > 0 and reported_reasoning is not None and not inline_think:
        r_tok = int(reported_reasoning)
        return r_tok, max(comp_tokens - r_tok, 0)

    think_chars = len(raw_reasoning) + len(inline_think)
    ans_chars = len(answer_text)
    total_chars = think_chars + ans_chars

    if comp_tokens > 0:
        if total_chars > 0:
            r_tok = round(comp_tokens * (think_chars / total_chars))
            return r_tok, max(comp_tokens - r_tok, 0)
        return 0, comp_tokens

    if inline_think:
        return round(think_chars / 4.0), round(ans_chars / 4.0)
    return reasoning_chunks, content_chunks


class LMStudioClient:
    """Thin HTTP + `lms` CLI client for LM Studio."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.lms_bin = shutil.which("lms") or str(Path.home() / ".lmstudio/bin/lms")

    def unload_all(self) -> None:
        subprocess.run(
            [self.lms_bin, "unload", "--all"],
            check=False,
            capture_output=True,
            text=True,
        )

    def load_model(self, cfg: ModelConfig) -> None:
        self.unload_all()
        cmd = [
            self.lms_bin,
            "load",
            cfg.model_id,
            "--context-length",
            str(cfg.ctx),
            "--yes",
        ]
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"lms load failed ({proc.returncode}): {msg}")

    def warmup(self, cfg: ModelConfig) -> None:
        payload: dict[str, Any] = {
            "model": cfg.model_id,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 16,
            "temperature": 0.0,
            "stream": False,
        }
        if cfg.extra_body:
            payload.update(cfg.extra_body)
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            resp.read()

    def ask(self, cfg: ModelConfig, task: SandboxTask) -> RunResult:
        max_tokens = task.max_tokens if task.max_tokens is not None else cfg.max_tokens
        payload: dict[str, Any] = {
            "model": cfg.model_id,
            "messages": [
                {"role": "system", "content": task.system_prompt},
                {"role": "user", "content": task.user_prompt},
            ],
            "temperature": cfg.temperature,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if cfg.extra_body:
            payload.update(cfg.extra_body)

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        t_start = time.monotonic()
        t_first: float | None = None
        reasoning_parts: list[str] = []
        content_parts: list[str] = []
        reasoning_chunks = 0
        content_chunks = 0
        finish_reason: str | None = None
        usage: dict[str, Any] = {}
        timed_out = False

        try:
            with urllib.request.urlopen(req, timeout=cfg.timeout_s) as resp:
                for raw_line in resp:
                    if time.monotonic() - t_start > cfg.timeout_s:
                        timed_out = True
                        break

                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break

                    chunk = json.loads(data_str)
                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    choice = choices[0]
                    if choice.get("finish_reason"):
                        finish_reason = choice["finish_reason"]

                    delta = choice.get("delta") or {}
                    r_piece = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    c_piece = delta.get("content") or ""

                    if r_piece:
                        if t_first is None:
                            t_first = time.monotonic()
                        reasoning_parts.append(r_piece)
                        reasoning_chunks += 1
                    if c_piece:
                        if t_first is None:
                            t_first = time.monotonic()
                        content_parts.append(c_piece)
                        content_chunks += 1
        except (TimeoutError, urllib.error.URLError) as exc:
            total_s = time.monotonic() - t_start
            is_timeout = isinstance(exc, TimeoutError) or "timed out" in str(exc).lower()
            status = "timeout" if is_timeout else "error"
            return RunResult(
                model=cfg.name,
                sandbox=task.sandbox,
                variant=task.variant,
                ttft_s=(t_first - t_start) if t_first is not None else total_s,
                total_s=total_s,
                tok_s=0.0,
                prompt_tokens_est=task.prompt_tokens_est,
                think_tokens=0,
                answer_tokens=0,
                think_text="".join(reasoning_parts).strip(),
                answer_text="".join(content_parts).strip(),
                status=status,
                error=str(exc),
            )
        except Exception as exc:  # noqa: BLE001 - isolate per-task failures so benchmark continues
            total_s = time.monotonic() - t_start
            return RunResult(
                model=cfg.name,
                sandbox=task.sandbox,
                variant=task.variant,
                ttft_s=(t_first - t_start) if t_first is not None else total_s,
                total_s=total_s,
                tok_s=0.0,
                prompt_tokens_est=task.prompt_tokens_est,
                think_tokens=0,
                answer_tokens=0,
                think_text="".join(reasoning_parts).strip(),
                answer_text="".join(content_parts).strip(),
                status="error",
                error=str(exc),
            )

        total_s = time.monotonic() - t_start
        ttft_s = (t_first - t_start) if t_first is not None else total_s

        raw_reasoning = "".join(reasoning_parts).strip()
        raw_content = "".join(content_parts)
        inline_think, answer_text = split_think_tags(raw_content)

        think_blocks = [t for t in (raw_reasoning, inline_think) if t]
        think_text = "\n\n".join(think_blocks)

        think_tokens, answer_tokens = _compute_token_counts(
            usage=usage,
            reasoning_chunks=reasoning_chunks,
            content_chunks=content_chunks,
            raw_reasoning=raw_reasoning,
            inline_think=inline_think,
            answer_text=answer_text,
        )
        total_out_tokens = think_tokens + answer_tokens
        gen_s = max(total_s - ttft_s, 1e-6)
        tok_s = (total_out_tokens / gen_s) if total_out_tokens > 0 else 0.0

        if timed_out:
            status = "timeout"
        elif finish_reason in ("stop", "length"):
            status = finish_reason
        else:
            status = finish_reason or "stop"

        return RunResult(
            model=cfg.name,
            sandbox=task.sandbox,
            variant=task.variant,
            ttft_s=round(ttft_s, 3),
            total_s=round(total_s, 3),
            tok_s=round(tok_s, 2),
            prompt_tokens_est=task.prompt_tokens_est,
            think_tokens=think_tokens,
            answer_tokens=answer_tokens,
            think_text=think_text,
            answer_text=answer_text,
            status=status,
            error="" if not timed_out else f"Exceeded timeout_s={cfg.timeout_s}s during stream",
        )
