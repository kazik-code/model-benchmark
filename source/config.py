"""Benchmark constants and core data structures."""

from dataclasses import dataclass
from pathlib import Path

BASE_URL = "http://127.0.0.1:1234/v1"
CTX = 12288
TIMEOUT_S = 180
MAX_TOKENS = 3072
TEMPERATURE = 0.2

SANDBOXES_DIR = Path("sandboxes")
RESULTS_DIR = Path("results")


@dataclass
class Task:
    sandbox: str
    variant: str
    system_prompt: str
    user_prompt: str
    prompt_tokens_est: int


@dataclass
class RunResult:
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
