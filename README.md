# llm-bench

> **Work in Progress**

Simple Python tool to compare local LLMs on my own use cases (running via **LM Studio** on Apple M4, 16 GB RAM).

## How It Works

Each test case lives in its own isolated **sandbox** — a frozen mini-project or datasheet excerpt with a realistic task based on problems I actually run into as an electronics engineering student: finding a bug, suggesting a design, or writing bare-metal code.

Every sandbox comes with **two prompt styles** so I can measure how much output quality changes with prompt precision:
- **Abstract (`goal`)** — *"here's the code/docs, solve this problem"*
- **Engineering (`spec`)** — *"do exactly X, Y, Z and just write the code"*

```mermaid
flowchart TD
    A["Pick a local model"] --> B["Pick a sandbox (C++ code or embedded docs)"]
    B --> C{"Prompt style"}
    C -->|"Abstract (goal)"| D["Local LLM solves the task via LM Studio"]
    C -->|"Engineering (spec)"| D
    D --> R["Save answers & metrics to results/"]
    R --> E["Speed metrics (TTFT, tok/s, thinking overhead)"]
    R --> F["Blind review (correctness & quality)"]
    E --> G["Compare models 1:1"]
    F --> G
```

## Usage

```bash
./model-benchmark
```
