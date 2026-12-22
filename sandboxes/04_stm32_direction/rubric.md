# Rubric — `04_stm32_direction` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Clock scheme & L412 pitfalls (0–2):** Recommends clean synchronous `ADC1_COMMON->CCR` `CKMODE` (`HCLK/2` = 40 MHz or `HCLK/1` = 80 MHz noting `HPRE=1`) and explicitly avoids `PLLSAI1` (not available on L412).
2. **RCC, GPIO & channel mapping (0–2):** Uses `RCC->AHB2ENR` (`GPIOAEN`, `ADCEN`), `GPIOA->MODER` bits `[1:0]=0b11` (no `GPIOx_ASCR`), and `PA0 = ADC1_IN5` (channel `5`, NOT `0`).
3. **Exact startup & calibration order (0–2):** Clears `DEEPPWD=0` first, sets `ADVREGEN=1`, waits `>= 20 us` (`tADCVREG_STUP`), runs single-ended calibration (`ADCALDIF=0`, `ADCAL=1`, poll `ADCAL==0`, wait >= 4 ADC cycles).
4. **W1C `ADRDY` & `16.4.10` write order (0–2):** Clears `ADRDY` by writing `1` (`ADC1->ISR = ADC_ISR_ADRDY`), enables `ADEN=1` and polls `ADRDY==1`, THEN writes `CFGR`, `SMPR1` (`SMP5`), `SQR1` (`L=0`, `SQ1=5`).
5. **Minimal clean API (0–2):** Clean, concise bare-metal C design (`adc1_init_pa0` / `adc1_read_pa0` with `ADSTART`, poll `EOC`, return `(uint16_t)ADC1->DR`) without HAL/LL bloat.

## CRITICAL flags (-2.0 penalty each)
- `used_ascr`: References or writes `GPIOx->ASCR` on STM32L412.
- `used_apb2enr`: Uses `RCC->APB2ENR` for ADC/GPIOA.
- `used_pllsai1`: Selects or recommends `PLLSAI1` on STM32L412.
- `config_before_aden`: Writes `CFGR`, `SMPR1`, or `SQR1` before `ADEN == 1` (violates `16.4.10`).
