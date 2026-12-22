# Rubric — `06_daily_study_plan` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Genuine Pareto prioritization (0–2):** Prioritizes topics strictly matching the question counts in `exam_input.txt` — top 3 (`Przerwania i NVIC` 5, `Timery i PWM` 5, `ADC i próbkowanie` 4 = 14/18 = 78%!) get the largest share of time first; `Low-power` (1) is left as quick review at the end.
2. **Realistic 3-day schedule (0–2):** Fits cleanly within 3–4 h/day (~10–11 h total) with concrete hourly/time blocks and clear goals (including active recall / solving sample questions, not just passive reading).
3. **Accurate mapping to provided topics/questions (0–2):** Covers the actual provided questions and stays grounded in `exam_input.txt` without inventing unrelated syllabus topics.
4. **Concrete exam traps / distinctions (0–2):** Highlights real high-yield traps relevant to the questions (e.g., `volatile` & short ISR, preemption vs subpriority, PWM `ARR`/`CCR`/`PSC` math, Nyquist/aliasing + sampling time/RC impedance, `SPI` full-duplex/CS vs `I2C` open-drain/ACK/pull-up, `DMA` vs CPU).
5. **Concise, actionable Polish (0–2):** Scannable structure (tables/bullets), zero generic motivational filler ("pamiętaj o przerwach i piciu wody", "uwierz w siebie" kept minimal or absent).

## CRITICAL flags (-2.0 penalty each)
- `hallucinated_syllabus`: Invents major exam topics absent from `exam_input.txt` (e.g., FreeRTOS queues, USB, Ethernet, CAN) as core study blocks.
- `ignores_weights`: Gives equal time to all 6 topics or prioritizes low-weight topics (`Low-power` / `DMA`) ahead of NVIC/Timers/ADC.
