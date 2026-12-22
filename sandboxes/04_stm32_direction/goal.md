I am starting a bare-metal C driver (CMSIS only, no HAL/LL) for reading a potentiometer on `PA0` with `ADC1` on a Nucleo-L412KB (`STM32L412KB`).

Based on the attached requirements and RM0394/DS12469 excerpt, what is the cleanest design direction — clock scheme, startup/calibration order, minimal API shape, and STM32L412-specific pitfalls to avoid?
