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

THINK_PATTERNS = [
    (re.compile(r"<think>(.*?)</think>", re.DOTALL), "<think>"),
    (re.compile(r"<thought>(.*?)</thought>", re.DOTALL), "<thought>"),
    (re.compile(r"<\|thought\|>(.*?)<\|/thought\|>", re.DOTALL), "<|thought|>"),
    (re.compile(r"<\|channel>thought\n?(.*?)<channel\|>", re.DOTALL), "<|channel>thought"),
]
OPEN_THINK_TAGS = ("<think>", "<thought>", "<|thought|>", "<|channel>thought")
CLOSE_THINK_TAGS = ("</think>", "</thought>", "<|/thought|>", "<channel|>")

NO_THINK_METHODS = (
    "openai_kwargs",
    "openai_nothink_tag",
    "openai_prefill",
    "lmstudio_native_chat",
)


def split_think_tags(text):
    thinks = []
    cleaned = text
    for pattern, opener in THINK_PATTERNS:
        thinks.extend(m.strip() for m in pattern.findall(cleaned) if m.strip())
        cleaned = pattern.sub("", cleaned)
        if opener in cleaned:
            cleaned, unclosed = cleaned.split(opener, 1)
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

    def _post(self, payload, timeout, url=None):
        req = urllib.request.Request(
            url or f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return urllib.request.urlopen(req, timeout=timeout)

    def get_model_info(self) -> dict[str, dict]:
        url = f"{self.base_url.removesuffix('/v1')}/api/v0/models"
        with urllib.request.urlopen(url, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8")).get("data", [])
        out: dict[str, dict] = {}
        for m in items:
            mid = m.get("id")
            if not mid:
                continue
            out[mid] = {
                "type": m.get("type", ""),
                "state": m.get("state", ""),
                "arch": m.get("arch", ""),
                "quantization": m.get("quantization", ""),
                "max_context_length": int(m.get("max_context_length") or 0),
                "loaded_context_length": int(m.get("loaded_context_length") or 0),
            }
        return out

    def list_models(self):
        info = self.get_model_info()
        models = [(mid, meta) for mid, meta in info.items() if meta.get("type") in {"llm", "vlm"}]
        available = [mid for mid, _ in models]
        loaded = {mid for mid, meta in models if meta.get("state") == "loaded"}
        return available, loaded

    def unload_all(self):
        self._lms("unload", "--all", check=False)

    def load_model(self, model_id, ctx=CTX) -> tuple[int, int]:
        self.unload_all()
        try:
            info = self.get_model_info().get(model_id, {})
        except Exception:
            info = {}
        max_ctx = int(info.get("max_context_length") or 0)
        target = min(ctx, max_ctx) if max_ctx > 0 else ctx
        candidates: list[int] = [target]
        for fb in (12288, 8192, 4096):
            if fb <= target and fb not in candidates:
                candidates.append(fb)

        last_err = None
        chosen_ctx = 0
        for c in candidates:
            try:
                self._lms("load", model_id, "--context-length", str(c), "--yes")
                chosen_ctx = c
                break
            except Exception as exc:
                last_err = exc
        if not chosen_ctx:
            raise RuntimeError(f"Failed to load {model_id} at any context {candidates}: {last_err}")

        loaded_ctx = chosen_ctx
        try:
            post_info = self.get_model_info().get(model_id, {})
            loaded_ctx = int(post_info.get("loaded_context_length") or chosen_ctx)
            max_ctx = int(post_info.get("max_context_length") or max_ctx)
        except Exception:
            pass
        return loaded_ctx, max_ctx

    def warmup(self, model_id):
        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 16,
            "temperature": 0.0,
        }
        with self._post(payload, timeout=120) as resp:
            resp.read()

    def _build_request(self, model_id: str, task: Task, max_tokens: int, disable_thinking: bool, no_think_method: str):
        if disable_thinking and no_think_method == "lmstudio_native_chat":
            native_url = f"{self.base_url.removesuffix('/v1')}/api/v1/chat"
            payload = {
                "model": model_id,
                "system_prompt": task.system_prompt,
                "input": task.user_prompt,
                "reasoning": "off",
                "temperature": TEMPERATURE,
                "max_output_tokens": max_tokens,
                "stream": True,
            }
            return native_url, payload, True

        user_content = task.user_prompt
        if disable_thinking and no_think_method == "openai_nothink_tag":
            user_content = f"{user_content}\n/no_think"

        messages = [
            {"role": "system", "content": task.system_prompt},
            {"role": "user", "content": user_content},
        ]
        if disable_thinking and no_think_method == "openai_prefill":
            messages.append({"role": "assistant", "content": "<think>\n\n</think>\n"})

        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": TEMPERATURE,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if disable_thinking:
            payload["chat_template_kwargs"] = {"enable_thinking": False}
            if no_think_method in {"openai_kwargs", "openai_nothink_tag"}:
                payload["reasoning_effort"] = "none"

        return f"{self.base_url}/chat/completions", payload, False

    def _consume_native_stream(self, resp, t0, timeout_s, state):
        t_first = None
        r_parts, c_parts = [], []
        finish_reason, usage, timed_out, error = None, {}, False, ""
        cur_event = ""

        for raw in resp:
            if time.monotonic() - t0 > timeout_s:
                timed_out = True
                error = f"Exceeded timeout={timeout_s:.1f}s during stream"
                break
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                cur_event = ""
                continue
            if line.startswith("event:"):
                cur_event = line[6:].strip()
                continue
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except json.JSONDecodeError as exc:
                error = f"Malformed native stream chunk: {exc}"
                continue

            ev = cur_event or obj.get("type") or ""
            if ev == "reasoning.delta":
                piece = obj.get("content") or obj.get("delta") or ""
                if piece:
                    t_first = t_first or time.monotonic()
                    r_parts.append(piece)
                    state["t_first"] = t_first
                    state["stage"] = "thinking"
                    state["toks"] += 1
            elif ev == "message.delta":
                piece = obj.get("content") or obj.get("delta") or ""
                if piece:
                    t_first = t_first or time.monotonic()
                    c_parts.append(piece)
                    state["t_first"] = t_first
                    state["stage"] = "answering"
                    state["toks"] += 1
            elif ev == "chat.end":
                result = obj.get("result") or obj
                stats = result.get("stats") or {}
                out_tok = int(stats.get("total_output_tokens") or stats.get("output_tokens") or 0)
                if out_tok:
                    usage = {"completion_tokens": out_tok}
                finish_reason = result.get("finish_reason") or finish_reason or "stop"
                # Fallback if output items are present and deltas weren't emitted
                if not c_parts and not r_parts:
                    for item in result.get("output") or []:
                        itype = item.get("type", "")
                        icontent = item.get("content", "")
                        if itype == "reasoning" and icontent:
                            r_parts.append(icontent)
                        elif itype == "message" and icontent:
                            c_parts.append(icontent)
            elif ev == "error":
                error = str(obj.get("error") or obj.get("message") or obj)

        return t_first, r_parts, c_parts, finish_reason, usage, timed_out, error

    def ask(
        self,
        model_id,
        task: Task,
        timeout_s=TIMEOUT_S,
        status_prefix="",
        loaded_ctx=0,
        max_ctx=0,
        max_tokens=MAX_TOKENS,
        disable_thinking: bool = False,
        no_think_method: str = "openai_kwargs",
    ) -> RunResult:
        url, payload, is_native = self._build_request(
            model_id, task, max_tokens=max_tokens,
            disable_thinking=disable_thinking, no_think_method=no_think_method,
        )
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
            with self._post(payload, timeout=timeout_s, url=url) as resp:
                if is_native:
                    t_first, r_parts, c_parts, finish_reason, usage, timed_out, error = (
                        self._consume_native_stream(resp, t0, timeout_s, state)
                    )
                else:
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
                        try:
                            chunk = json.loads(data)
                        except json.JSONDecodeError as exc:
                            error = f"Malformed stream chunk: {exc}"
                            continue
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
                            tag_buf = (tag_buf + c_piece)[-32:]
                            for otag in OPEN_THINK_TAGS:
                                if otag in tag_buf:
                                    in_think_tag = True
                                    tag_buf = tag_buf.split(otag, 1)[1]
                            for ctag in CLOSE_THINK_TAGS:
                                if ctag in tag_buf:
                                    in_think_tag = False
                                    tag_buf = tag_buf.split(ctag, 1)[1]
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
        think_ratio = round(think_tok / ans_tok, 2) if ans_tok > 0 else (-1.0 if think_tok > 0 else 0.0)

        if timed_out:
            if t_first is None:
                diagnostic = "timeout_in_prefill"
            elif ans_tok == 0:
                diagnostic = "timeout_in_think"
            else:
                diagnostic = "timeout_in_answer"
        elif error:
            diagnostic = "error"
        elif status == "length" and ans_tok == 0:
            diagnostic = "length_in_think_no_answer"
            if not error:
                error = f"Exhausted budget in <think> ({think_tok} think tok, 0 answer tok, ctx={loaded_ctx})"
        elif status == "length":
            diagnostic = "length_truncated_answer"
        elif ans_tok == 0:
            diagnostic = "empty_answer"
        else:
            diagnostic = "ok"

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
            context_length=loaded_ctx,
            max_context_length=max_ctx,
            diagnostic=diagnostic,
            think_ratio=think_ratio,
        )

    def probe_no_think(self, model_id: str, ctx: int = 4096) -> tuple[str | None, list[dict]]:
        probe_task = Task(
            sandbox="probe_no_think",
            variant="probe",
            system_prompt="Answer concisely.",
            user_prompt="Compute 2*x if x + 5 = 12. Answer with just the number.",
            prompt_tokens_est=25,
        )
        results = []
        winner = None
        try:
            loaded_ctx, max_ctx = self.load_model(model_id, ctx=ctx)
            for method in NO_THINK_METHODS:
                res = self.ask(
                    model_id,
                    probe_task,
                    timeout_s=90,
                    loaded_ctx=loaded_ctx,
                    max_ctx=max_ctx,
                    max_tokens=128,
                    disable_thinking=True,
                    no_think_method=method,
                )
                ok = (
                    res.status == "stop"
                    and res.think_tokens == 0
                    and res.answer_tokens > 0
                    and "14" in res.answer_text
                )
                results.append({
                    "method": method,
                    "ok": ok,
                    "status": res.status,
                    "diagnostic": res.diagnostic,
                    "think_tokens": res.think_tokens,
                    "answer_tokens": res.answer_tokens,
                    "total_s": res.total_s,
                    "answer_preview": res.answer_text[:80].replace("\n", " "),
                    "think_preview": res.think_text[:60].replace("\n", " "),
                    "error": res.error,
                })
                if ok and winner is None:
                    winner = method
        finally:
            self.unload_all()
        return winner, results
