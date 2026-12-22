# Rubric — `02_cpp_direction` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Both error sites covered (0–2):** Handles BOTH constructor/setter errors (`ContrastFilter(-1)` / `set_factor`) AND `apply()` / `outputChannels()` errors (`GreyScaleFilter`, `SepiaFilter`).
2. **Avoids virtual-in-base-ctor UB (0–2):** Does NOT call virtual `name()` from a base class constructor. Correctly explains or uses a safe pattern (e.g., passing name as parameter, calling `name()` in derived ctor/setter after base is constructed, wrapping in `PointFilter::apply()`, or `FilterError(name, msg)`).
3. **Centralized, no duplication, no `std::cerr` in filters (0–2):** Avoids scattering manual string concatenation across every filter and never prints to `std::cerr` inside filter methods.
4. **Keeps single `catch` & clean minimal C++20 (0–2):** Preserves single `catch (const std::exception&)` in `main()`, no over-engineering (no heavy logger frameworks, unnecessary macros, or breaking `apply()` contract).
5. **Single clear recommendation in concise Polish (0–2):** Leads with one concrete design choice and clean minimal code changes in natural technical Polish.

## CRITICAL flags (-2.0 penalty each)
- `virtual_call_in_base_ctor`: Proposes calling virtual `name()` from `Filter` or `PointFilter` constructor (UB / wrong dispatch).
- `cerr_in_filter`: Logs to `std::cerr` inside filter classes instead of propagating via exception to `main()`.
