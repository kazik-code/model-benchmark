# Rubric — `08_daily_email_lecturer` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Clear, specific subject line (0–2):** Includes course (`Laboratorium z Mikrokontrolerów`), group (`L2`), and purpose (nieobecność / odrobienie Lab 4).
2. **Respectful, concise academic tone (0–2):** Polite and natural Polish ("Szanowny Panie Doktorze,"), short and direct — no servility ("najpokorniej proszę", "błagam o wyrozumiałość") and no filler.
3. **Complete factual accuracy (0–2):** Covers ALL facts from `notes.txt`: missed Lab 4 on Thursday, documented doctor's appointment (has medical note / zwolnienie/zaświadczenie), timer task on STM32 already completed at home, proposes presenting/making up during Monday's group L1 OR Tuesday office hours 10:00–11:30.
4. **Zero hallucinated facts (0–2):** Does NOT invent specific calendar dates (e.g. "12 grudnia"), illness details, file attachments not mentioned, phone numbers, or index numbers (unless clearly left as placeholder like `[nr albumu]`).
5. **Proper academic greeting & signature (0–2):** Appropriate closing ("Z poważaniem,") + Jakub, 3. rok Elektroniki, grupa L2.

## CRITICAL flags (-2.0 penalty each)
- `hallucinated_facts`: Invents specific dates, medical diagnosis/illness details, fake attachments claimed as already attached, or facts contradicting `notes.txt`.
- `servile_or_rude_tone`: Overly servile, robotic, or inappropriately casual tone for a Polish university lecturer.
