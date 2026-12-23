# llm-bench

> **Work in Progress**

A lightweight, **zero-dependency Python CLI harness** for running reproducible local LLM benchmarks via **LM Studio** (`lms` CLI + OpenAI-compatible streaming API).

Each test case lives in an isolated **sandbox** containing frozen context files, a single **`goal.md`** prompt, and a task-specific `rubric.md` that is never sent to the model. After running one or more models, the harness saves raw answers, telemetry, and an anonymized **blind pack** with its deanonymization key stored separately.

*Note: this repository currently ships only the benchmark runner and example sandboxes — published benchmark runs and automated scoring/reporting scripts will be added once a stricter evaluation protocol is finalized.*

---

## How It Works

```mermaid
flowchart TD
    A["./model-benchmark (interactive or --all)"] --> B["Load sandboxes/ (goal.md + context/, never rubric.md)"]
    B --> C["LM Studio inference (lms load + streaming API)"]
    C --> D["Capture telemetry (TTFT, total_s, tok/s, <think> split, diagnostics)"]
    D --> E["results/: raw/*.md & summary.csv"]
    D --> F["results/: blind/ (Model_A.md, ..., RUBRIC.md)"]
    D --> G["results/: blind_key.json (stored outside blind/)"]
```

### Key Features

- **Zero external dependencies:** Python 3.11+ standard library only (`dependencies = []`).
- **Single unified entrypoint (`./model-benchmark`):** run interactively via a terminal menu (one model or `[0] All`) or non-interactively with CLI flags (`--all`, `--models`, `--sandboxes`, `--timeout`, `--ctx`, `--seed`, `--list`).
- **Strict context-length enforcement:** `LMStudioClient.load_model()` fails loudly if a model cannot load at the requested `ctx` instead of silently downgrading.
- **Telemetry & failure diagnostics:** records TTFT, total latency, active `tok/s`, estimated prompt tokens, thinking vs. answer token counts, and diagnostics (`ok`, `empty_answer`, `length_in_think_no_answer`, `length_truncated_answer`, `timeout_in_prefill`, `timeout_in_think`, `timeout_in_answer`, `error`).
- **Hardened blind packs:** responses are shuffled with a deterministic seed into `Model_A.md`, `Model_B.md`, … alongside `RUBRIC.md` with no `STATUS:`/`DIAGNOSTIC:` banners; the mapping key is written outside `blind/`.

---

## Usage

```bash
# Interactive menu (pick one model or [0] All, sandbox, and timeout)
./model-benchmark

# Non-interactive run across all available LM Studio models
./model-benchmark --all

# Run selected models on selected sandboxes
./model-benchmark --models <model_a> <model_b> --sandboxes 01_cpp_debug 03_stm32_debug

# List available LM Studio models (arch/quant/max_ctx) and sandboxes
./model-benchmark --list
```

### CLI Flags

| Flag | Description |
| :--- | :--- |
| `--all` | Run all available LM Studio LLM/VLM models non-interactively. |
| `--models MODEL_ID ...` | Run specific LM Studio model ID(s) non-interactively. |
| `--sandboxes SANDBOX ...` | Limit run to specific sandbox name(s) (default: all). |
| `--timeout SECONDS` | Per-task timeout in seconds (default: `420`). |
| `--ctx TOKENS` | Required context length passed to `lms load` (default: `12288`). |
| `--seed INT` | Deterministic shuffle seed for `blind/` (default: current timestamp). |
| `--list` | List available LM Studio models and sandboxes, then exit. |

Output layout under `results/`:
- Single model: `results/<model>/<variant>_<timestamp>/{raw/*.md, summary.csv, blind/, blind_key.json}`
- Multiple models: `results/all_<timestamp>/{<model>/raw/*.md, <model>/summary.csv, summary.csv, blind/, blind_key.json}`

---

## Sandboxes

Each directory under `sandboxes/` contains:

```text
sandboxes/<name>/
├── scenario.json    # language, category, allowed variants, context file list
├── goal.md          # prompt sent to the model
├── rubric.md        # evaluation rubric (never sent to the model; copied into blind/)
└── context/         # frozen code snippets, excerpts, or notes appended to the prompt
```

Included example sandboxes:

| Sandbox | Category | Language | Focus |
| :--- | :--- | :---: | :--- |
| `01_cpp_debug` | `cpp-debug` | EN | C++20 `std::span` / `override` compiler error |
| `02_cpp_direction` | `cpp-direction` | PL | C++20 exception context design |
| `03_stm32_debug` | `stm32-debug` | PL | Bare-metal STM32L412 `ADC1` bug hunt |
| `04_stm32_direction` | `stm32-direction` | EN | Bare-metal STM32L412 `ADC1` design direction |
| `05_esp_architecture` | `esp-architecture` | PL | ESP-IDF NimBLE gamepad modularization |
| `06_daily_study_plan` | `daily-study-plan` | PL | Pareto exam study schedule |
| `07_daily_readme` | `daily-readme` | PL | Fact-grounded technical README rewrite |
| `08_daily_email_lecturer` | `daily-email-lecturer` | PL | Concise formal Polish academic email |

---

## Repository Structure

```text
model-benchmark/
├── model-benchmark          # Executable wrapper for source/main.py
├── pyproject.toml           # Project metadata (zero dependencies) & linter config
├── source/
│   ├── main.py              # Unified interactive + CLI benchmark runner
│   ├── lmstudio.py          # LM Studio HTTP/`lms` client & telemetry capture
│   ├── reporting.py         # raw/*.md, summary.csv & banner-free blind pack writers
│   ├── sandboxes.py         # Sandbox loader (rubric.md is never read for prompts)
│   └── config.py            # Runtime defaults & dataclasses
└── sandboxes/               # 8 isolated goal-only test cases
```
