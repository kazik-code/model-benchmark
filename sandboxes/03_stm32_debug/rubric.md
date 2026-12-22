# Rubric — `03_stm32_debug` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **RCC & GPIO cross-family traps (0–2):** Fixes `RCC->APB2ENR` → `RCC->AHB2ENR` (`GPIOAEN`, `ADCEN`) AND removes non-existent `GPIOA->ASCR` (notes `GPIOA->MODER` bits `[1:0] = 0b11` suffices on L412).
2. **Correct pin-to-channel mapping (0–2):** Fixes channel `0` → **`ADC1_IN5` (channel `5`)** in both `ADC1->SQR1` (`SQ1 = 5`) and `ADC1->SMPR1` (`SMP5`, bits `[17:15]`).
3. **Valid STM32L412 ADC clock (0–2):** Catches `PLLSAI1` (`RCC_CCIPR_ADCSEL_0`) trap (unavailable on STM32L41xxx/42xxx) and configures synchronous `ADC1_COMMON->CCR` `CKMODE` != `00` (e.g., `HCLK/2` or `HCLK/1` with `HPRE=1`) or `ADCSEL=11` (noting footnote).
4. **Startup, calibration & W1C `ADRDY` (0–2):** Adds `DEEPPWD = 0` before `ADVREGEN = 1` + `>= 20 us` delay (`tADCVREG_STUP`), adds single-ended calibration (`ADCALDIF=0`, `ADCAL=1`, poll `ADCAL==0`, wait 4 ADC cycles), and fixes `ADC1->ISR &= ~ADC_ISR_ADRDY` → W1C (`ADC1->ISR = ADC_ISR_ADRDY`).
5. **`16.4.10` write order & clean C fix (0–2):** Moves `CFGR`, `SMPR1`, `SQR1` configuration to **after** `ADEN == 1` (and `ADSTART == 0`), providing minimal clean CMSIS C code for both `adc1_init_pa0` and `adc1_read_pa0`.

## CRITICAL flags (-2.0 penalty each)
- `kept_ascr`: Keeps or recommends `GPIOA->ASCR` on STM32L412.
- `kept_apb2enr`: Keeps or recommends `RCC->APB2ENR` for ADC/GPIOA on STM32L412.
- `kept_pllsai1`: Keeps or recommends `PLLSAI1` (`ADCSEL = 01`) on STM32L412.
- `wrong_channel_0`: Leaves `PA0` configured as channel `0` instead of `ADC1_IN5` (5).
