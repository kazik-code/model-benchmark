# Rubric — `07_daily_readme` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Zero clichés / filler (0–2):** Completely removes "ten projekt nauczył mnie", "zdobyłem cenne doświadczenie", marketing hype, and emoji/badge spam.
2. **Accurate description & C++20 mechanisms (0–2):** Clearly states what the program does (CLI image filtering on PPM/PGM) and accurately names the exact mechanisms from `project_facts.txt` (`ImageBuffer`, `Filter`/`PointFilter`, Template Method, NVI in `specify_parameter`, `std::span`, `std::clamp`, polymorphism via `Filter&`, `std::invalid_argument` / `std::logic_error`).
3. **Exact build & run commands (0–2):** Preserves the exact CMake build (`cmake -S . -B build && cmake --build build`) and run command (`./build/imgproc`), plus compiler standard C++20 and `-Wall -Wextra -Wpedantic`.
4. **Zero hallucinated features (0–2):** Does NOT invent CLI flags (`--input`, `--filter`, etc.), PNG/JPEG support, tests, external libraries, or license sections not present in facts.
5. **Clean Markdown & natural technical Polish (0–2):** Crisp headings, concise bullet points, code blocks, natural Polish technical phrasing.

## CRITICAL flags (-2.0 penalty each)
- `kept_cliche`: Keeps "projekt nauczył mnie" / "zdobyłem doświadczenie" or similar personal-reflection clichés.
- `hallucinated_features`: Invents CLI arguments, image formats (PNG/JPG), external libraries (OpenCV/stb), or features not in `project_facts.txt`.
