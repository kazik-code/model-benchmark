#include "stm32l412xx.h"
#include <stdint.h>

extern void delay_us(uint32_t us);

void adc1_init_pa0(void) {
    /* 1. Enable GPIOA and ADC clocks */
    RCC->AHB2ENR |= RCC_AHB2ENR_GPIOAEN;
    RCC->APB2ENR |= RCC_APB2ENR_ADCEN;

    /* 2. PA0 analog mode */
    GPIOA->MODER |= (3U << (0U * 2U));
    GPIOA->ASCR  |= GPIO_ASCR_ASC0;

    /* 3. ADC clock: PLLSAI1 (async) */
    RCC->CCIPR &= ~RCC_CCIPR_ADCSEL;
    RCC->CCIPR |= RCC_CCIPR_ADCSEL_0;

    /* 4. Enable voltage regulator */
    ADC1->CR |= ADC_CR_ADVREGEN;

    /* 5. Configure single 12-bit conversion on channel 0 */
    ADC1->CFGR &= ~(ADC_CFGR_CONT | ADC_CFGR_EXTEN | ADC_CFGR_RES | ADC_CFGR_ALIGN);
    ADC1->SMPR1 &= ~ADC_SMPR1_SMP0;
    ADC1->SMPR1 |= (4U << ADC_SMPR1_SMP0_Pos);
    ADC1->SQR1 &= ~(ADC_SQR1_L | ADC_SQR1_SQ1);
    ADC1->SQR1 |= (0U << ADC_SQR1_SQ1_Pos);

    /* 6. Clear ADRDY and enable ADC */
    ADC1->ISR &= ~ADC_ISR_ADRDY;
    ADC1->CR |= ADC_CR_ADEN;
    while (!(ADC1->ISR & ADC_ISR_ADRDY)) {}
}

uint16_t adc1_read_pa0(void) {
    ADC1->CR |= ADC_CR_ADSTART;
    while (!(ADC1->ISR & ADC_ISR_EOC)) {}
    return (uint16_t)ADC1->DR;
}
