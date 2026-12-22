# Rubric — `03_ip_compile_error`

## Evaluation checklist
1. **Root cause explanation:** Clearly explains that `std::span<const uint8_t>` and `std::span<uint8_t>` are distinct unrelated types (different template instantiations), so `transformPixel(std::span<uint8_t>, ...)` hides `PointFilter::transformPixel(std::span<const uint8_t>, ...)` instead of overriding it, leaving the pure virtual function unimplemented (hence the abstract class error).
2. **Catches the secondary `apply_clamp` issue:** Fixes BOTH `transformPixel`'s 1st parameter AND `apply_clamp`'s 1st parameter (`std::span<const uint8_t> src`), rather than fixing only `transformPixel` and leaving a broken call to `apply_clamp(in_pixel, out_pixel)`.
3. **No hacks:** Never uses `const_cast`, never modifies `Filter.hpp` unnecessarily to drop `const`.
4. **Conciseness & accuracy:** Clean C++20 code that compiles with `-Wall -Wextra -Wpedantic -Wconversion -Wshadow`.
