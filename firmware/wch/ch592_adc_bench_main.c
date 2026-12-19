/* One-shot non-radio voltage diagnostic on the verified CH592 PM reference
 * PA5 button. Not production firmware; independent power cutoff required. */
#include "CH59x_common.h"
#include "ch592_adc_diagnostic.h"
#include "ch592_integrated_owner.h"

#if !defined(FMH_CH592_ADC_BENCH) || FMH_CH592_ADC_BENCH != 1
#error "Explicit ADC bench opt-in required"
#endif

/* Debugger-only data. Status 1=waiting for local press, 2=acquisition,
 * 0x100+ADC diagnostic status=done. No voltage estimate in raw mode. */
volatile uint32_t fmh_adc_bench_status;
volatile uint16_t fmh_adc_bench_raw[FMH_WCH_BATTERY_SAMPLES];

int main(void)
{
    fmh_owner_gate gate = {0};
    SetSysClock(CLK_SOURCE_PLL_60MHz);
    GPIOA_ModeCfg(GPIO_Pin_5, GPIO_ModeIN_PU);
    PFIC_DisableIRQ(ADC_IRQn);
    fmh_adc_bench_status = 1u;
    for (;;) {
        bool pressed = GPIOA_ReadPortPin(GPIO_Pin_5) == 0;
        if (fmh_owner_sample(&gate, pressed, false) == FMH_OWNER_START)
            break;
        mDelaymS(10);
    }
    fmh_adc_bench_status = 2u;
    fmh_ch592_adc_diag_result result;
    fmh_ch592_adc_diag_status status = fmh_ch592_adc_diag_run(true, 4, 0, &result);
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
        fmh_adc_bench_raw[i] = result.raw[i];
    fmh_adc_bench_status = 0x100u + (uint32_t)status;
    /* Do not repeat, transmit, sleep autonomously or persist data. */
    for (;;) {}
}
