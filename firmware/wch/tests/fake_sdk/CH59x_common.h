/* Minimal synthetic register interface for testing control flow, not silicon. */
#ifndef FMH_FAKE_CH59X_COMMON_H
#define FMH_FAKE_CH59X_COMMON_H
#include <stdint.h>
extern uint8_t R8_ADC_CFG, R8_ADC_CHANNEL, R8_ADC_INT_FLAG, R8_ADC_CTRL_DMA,
    R8_ADC_DMA_IF, R8_TKEY_CFG, R8_TKEY_CONVERT;
extern uint16_t R16_ADC_DATA;
extern uint32_t R32_ADC_SCAN_CFG2;
uint8_t *fake_convert_register(void);
#define R8_ADC_CONVERT (*fake_convert_register())
#define RB_ADC_DATA 0x0FFFu
#define RB_ADC_START 0x01u
#define RB_ADC_PGA_GAIN2 0x02u
#define RB_ADC_POWER_ON 0x01u
#define RB_ADC_IF_EOC 0x80u
#define RB_ADC_IF_DMA_END 0x08u
#define RB_ADC_IF_END_ADC 0x10u
#define RB_ADC_IE_SCAN_END 0x00200000u
#define RB_ADC_IF_SCAN_END 0x01000000u
#define RB_TKEY_PWR_ON 0x01u
#define RB_TKEY_AUTO_EN 0x20u
#define RB_TKEY_DMA_EN 0x40u
#define RB_TKEY_START 0x01u
void ADC_InterBATSampInit(void);
#endif
