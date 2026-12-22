I want to add a gamma correction filter to `PointFilters.hpp` that fits naturally into the rest of the codebase:
- It should work on both 1-channel and 3-channel images.
- Users should be able to inspect and adjust the gamma parameter interactively just like the other configurable filters (with sensible bounds and validation).

Write the complete class so it can be dropped straight into `include/JN/PointFilters.hpp`.
