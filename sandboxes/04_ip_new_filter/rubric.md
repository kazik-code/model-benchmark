# Rubric — `04_ip_new_filter`

## Evaluation checklist
1. **Respects `Filter.hpp` contract (especially in `goal.md`):**
   - Inherits from `PointFilter` (`final`).
   - Does NOT override `specify_parameter()` (non-virtual NVI) or `apply()` (`final`).
   - Overrides `parameter_info()` returning `ParameterInfo{"gamma", kMinGamma, kMaxGamma, m_gamma}` and `protected` `set_parameter_value(double)` delegating to `set_gamma`.
2. **Validation:** `set_gamma` checks `std::isnan` and range (`> 0`, e.g. `[0.1, 5.0]`), throws `std::invalid_argument` prefixed with `name()`.
3. **Math & type safety:** Normalizes `[0, 255]` to `[0.0, 1.0]`, applies `std::pow`, scales by `255.0`, rounds/clamps to `[0, 255]`, and casts cleanly to `uint8_t` (no `-Wconversion` narrowing warning, no `0^0` / negative base issues).
4. **Channel handling:** Loops `0..in_pixel.size()-1`, supporting both 1-channel and 3-channel images cleanly.
5. **Bonus:** Precomputes a 256-byte `std::array<uint8_t, 256>` lookup table in `set_gamma` instead of calling `std::pow` per pixel channel.
