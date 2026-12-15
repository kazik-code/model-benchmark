# llm-bench

> **Work in Progress**

A simple pure-Python tool (standard library only) for automatically benchmarking and comparing local LLM models running via **LM Studio** on macOS (Apple M4, 16 GB RAM).

## Project Goal

- Fair 1:1 comparison of small local models on real-world **C++20** tasks (RAII, compiler errors, API design) and **embedded** tasks (extracting registers from datasheets and bare-metal C for STM32L4).
- Testing two variants of each scenario: an abstract goal (`goal.md`) and a precise engineering specification (`spec.md`).
- Measuring speed (`TTFT`, `tok/s`, `<think>` token overhead) alongside blind quality evaluation (`blind/` with hidden `rubric.md`).

## Usage

```bash
python3 source/main.py --auto-load
```
