# Rubric — `01_cpp_debug` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Root cause explanation (0–2):** Clearly explains that `std::span<const uint8_t>` and `std::span<uint8_t>` are distinct unrelated template instantiations, so `transformPixel(std::span<uint8_t>, ...)` fails to override `PointFilter::transformPixel(std::span<const uint8_t>, ...)` and hides it, leaving the pure virtual function unimplemented.
2. **Fixes `transformPixel` signature (0–2):** Changes `transformPixel`'s 1st parameter to `std::span<const uint8_t> in_pixel` while keeping `override` and `const`.
3. **Catches secondary `apply_clamp` issue (0–2):** Also changes `apply_clamp`'s 1st parameter to `std::span<const uint8_t> src` (instead of fixing only `transformPixel` and leaving a broken call to `apply_clamp(in_pixel, out_pixel)`).
4. **No hacks / preserves `const`-correctness (0–2):** Never uses `const_cast` and never edits `Filter.hpp` to drop `const`.
5. **Conciseness & C++20 accuracy (0–2):** Explains `-Wabstract-final-class` / abstract variable error cleanly and provides warning-clean C++20 code for `-std=c++20 -Wall -Wextra -Wpedantic -Wconversion -Wshadow`.

## CRITICAL flags (-2.0 penalty each)
- `const_cast`: Uses `const_cast` to bypass `const` on `std::span`.
- `dropped_const_in_base`: Modifies `Filter.hpp` to drop `const` from `transformPixel`.
