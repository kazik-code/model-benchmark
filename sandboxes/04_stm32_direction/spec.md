Recommend one clock scheme and design two minimal bare-metal C functions using STM32L4 CMSIS structs (`stm32l412xx.h`: `RCC`, `GPIOA`, `ADC1`, `ADC1_COMMON`) strictly matching `requirements.txt` and `stm32l412_ref_excerpt.txt`:

1. `void adc1_init_pa0(void);`
2. `uint16_t adc1_read_pa0(void);`

Requirements:
- Recommend synchronous `CKMODE` (avoid `PLLSAI1`, unavailable on STM32L412).
- Enable `GPIOA` and `ADC1` in `RCC->AHB2ENR`; configure `PA0` (`ADC1_IN5`, channel `5`) in `GPIOA->MODER` (no `GPIOx_ASCR`).
- Follow exact startup order (`DEEPPWD=0`, `ADVREGEN=1`, `delay_us(20)`, `ADCALDIF=0`, `ADCAL=1`, poll `ADCAL==0`, wait >= 4 ADC clock cycles, W1C `ADRDY`, `ADEN=1`, poll `ADRDY==1`).
- Obey `16.4.10`: configure `CFGR`, `SMPR1` (`SMP5`), and `SQR1` (`L=0`, `SQ1=5`) only after `ADEN=1` and `ADSTART=0`.
- Implement blocking single read via `ADSTART`, poll `EOC`, return `(uint16_t)ADC1->DR`.
