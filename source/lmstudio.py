"""LM Studio HTTP + `lms` CLI client."""

import json
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from config import BASE_URL, CTX, MAX_TOKENS, TEMPERATURE, TIMEOUT_S, RunResult, Task

THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL)


def split_think_tags(text):
    thinks = [m.strip() for m in THINK_RE.findall(text) if m.strip()]
    cleaned = THINK_RE.sub("", text)
    if "<think>" in cleaned:
        cleaned, unclosed = cleaned.split("<think>", 1)
        if unclosed.strip():
            thinks.append(unclosed.strip())
    return "\n\n".join(thinks), cleaned.strip()


def _count_tokens(usage, r_chunks, c_chunks, think_text, answer_text):
    total = int(usage.get("completion_tokens") or 0)
    if total > 0:
        chars = len(think_text) + len(answer_text)
        r_tok = round(total * len(think_text) / chars) if chars else 0
        return r_tok, max(total - r_tok, 0)
    if think_text and r_chunks == 0:
        return round(len(think_text) / 4), round(len(answer_text) / 4)
    return r_chunks, c_chunks


class LMStudioClient:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.lms_bin = shutil.which("lms") or str(Path.home() / ".lmstudio/bin/lms")

    def _lms(self, *args, check=True):
        proc = subprocess.run([self.lms_bin, *args], capture_output=True, text=True)
        if check and proc.returncode != 0:
            raise RuntimeError(f"lms {' '.join(args)} failed: {(proc.stderr or proc.stdout).strip()}")
        return proc.stdout

    def _post(self, payload, timeout):
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return urllib.request.urlopen(req, timeout=timeout)

    def list_models(self):
        url = f"{self.base_url.removesuffix('/v1')}/api/v0/models"
        with urllib.request.urlopen(url, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8")).get("data", [])
        models = [m for m in items if m.get("type") in {"llm", "vlm"} and m.get("id")]
        available = [m["id"] for m in models]
        loaded = {m["id"] for m in models if m.get("state") == "loaded"}
        return available, loaded

    def unload_all(self):
        self._lms("unload", "--all", check=False)

    def load_model(self, model_id):
        self.unload_all()
        self._lms("load", model_id, "--context-length", str(CTX), "--yes")

    def warmup(self, model_id):
        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 16,
            "temperature": 0.0,
        }
        with self._post(payload, timeout=60) as resp:
            resp.read()

    def ask(self, model_id, task: Task, timeout_s=TIMEOUT_S, status_prefix="") -> RunResult:
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": task.system_prompt},
                {"role": "user", "content": task.user_prompt},
            ],
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        t0 = time.monotonic()
        t_first = None
        r_parts, c_parts = [], []
        finish_reason, usage, timed_out, error = None, {}, False, ""
        state = {"stage": "prefill", "t_first": None, "toks": 0}
        stop_ev = threading.Event()

        def _ticker():
            while not stop_ev.wait(0.5):
                elapsed = time.monotonic() - t0
                if state["t_first"] is None:
                    msg = f"prefill {elapsed:.0f}s..."
                else:
                    ttft = state["t_first"] - t0
                    speed = state["toks"] / max(time.monotonic() - state["t_first"], 1e-6)
                    msg = f"TTFT {ttft:.1f}s | {state['stage']} {state['toks']} tok ({speed:.1f} tok/s, {elapsed:.0f}s)"
                print(f"\r{status_prefix}{msg}\033[K", end="", flush=True)

        ticker = threading.Thread(target=_ticker, daemon=True) if status_prefix else None
        if ticker:
            print(f"\r{status_prefix}prefill 0s...\033[K", end="", flush=True)
            ticker.start()

        in_think_tag = False
        tag_buf = ""
        try:
            with self._post(payload, timeout=timeout_s) as resp:
                for raw in resp:
                    if time.monotonic() - t0 > timeout_s:
                        timed_out = True
                        error = f"Exceeded timeout={timeout_s:.1f}s during stream"
                        break
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    usage = chunk.get("usage") or usage
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    finish_reason = choices[0].get("finish_reason") or finish_reason
                    delta = choices[0].get("delta") or {}
                    r_piece = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    c_piece = delta.get("content") or ""
                    if r_piece:
                        t_first = t_first or time.monotonic()
                        r_parts.append(r_piece)
                        state["t_first"] = t_first
                        state["stage"] = "thinking"
                        state["toks"] += 1
                    if c_piece:
                        t_first = t_first or time.monotonic()
                        c_parts.append(c_piece)
                        tag_buf = (tag_buf + c_piece)[-16:]
                        if "<think>" in tag_buf:
                            in_think_tag = True
                            tag_buf = tag_buf.split("<think>", 1)[1]
                        if "</think>" in tag_buf:
                            in_think_tag = False
                            tag_buf = tag_buf.split("</think>", 1)[1]
                        state["t_first"] = t_first
                        state["stage"] = "thinking" if in_think_tag else "answering"
                        state["toks"] += 1
        except Exception as exc:
            timed_out = isinstance(exc, TimeoutError) or "timed out" in str(exc).lower()
            error = str(exc)
        finally:
            if ticker:
                stop_ev.set()
                ticker.join(timeout=1.0)

        total_s = time.monotonic() - t0
        ttft_s = (t_first - t0) if t_first else total_s
        inline_think, answer = split_think_tags("".join(c_parts))
        think = "\n\n".join(p for p in ("".join(r_parts).strip(), inline_think) if p)
        think_tok, ans_tok = _count_tokens(usage, len(r_parts), len(c_parts), think, answer)
        tok_s = (think_tok + ans_tok) / max(total_s - ttft_s, 1e-6) if (think_tok + ans_tok) else 0.0
        status = "timeout" if timed_out else ("error" if error else (finish_reason or "stop"))

        return RunResult(
            model=model_id,
            sandbox=task.sandbox,
            variant=task.variant,
            ttft_s=round(ttft_s, 3),
            total_s=round(total_s, 3),
            tok_s=round(tok_s, 2),
            prompt_tokens_est=task.prompt_tokens_est,
            think_tokens=think_tok,
            answer_tokens=ans_tok,
            think_text=think,
            answer_text=answer,
            status=status,
            error=error,
        )
