Implement `GammaFilter final : public PointFilter` in `namespace JN` matching the exact NVI contract in `Filter.hpp` and conventions in `PointFilters.hpp`:
- Constants: `kMinGamma = 0.1`, `kMaxGamma = 5.0`, default `gamma = 1.0`.
- `explicit GammaFilter(double gamma = 1.0)` calling `set_gamma(gamma)`.
- `set_gamma(double gamma)` validating `std::isnan(gamma)` and `[kMinGamma, kMaxGamma]` and throwing `std::invalid_argument(name() + ": ...")` on invalid input.
- Override `name()` (`"Gamma"`), `parameter_info()`, `set_parameter_value(double)`, and `transformPixel(...)` using `255.0 * std::pow(c / 255.0, gamma)` (or a 256-entry LUT rebuilt when gamma changes), clamped to `[0, 255]` and rounded cleanly without `-Wconversion` warnings.
- Do not override `specify_parameter` or `apply` (which is `final`).
