#include "CH59x_common.h"
#include "ch592_adc_diagnostic.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Existing fake register interface, no hardware or SDK implementation. */
uint8_t R8_ADC_CFG, R8_ADC_CHANNEL, R8_ADC_INT_FLAG, R8_ADC_CTRL_DMA,
    R8_ADC_DMA_IF, R8_TKEY_CFG, R8_TKEY_CONVERT;
uint16_t R16_ADC_DATA;
uint32_t R32_ADC_SCAN_CFG2;
static uint8_t convert_reg = RB_ADC_PGA_GAIN2;
static unsigned conversions, freeze_after = 10, init_calls, delay_calls;
static uint16_t expected_delay = 4;
static bool missing_eoc, saturated;

uint8_t *fake_convert_register(void)
{
    if ((convert_reg & RB_ADC_START) && (R8_ADC_CFG & RB_ADC_POWER_ON) &&
        conversions < freeze_after) {
        convert_reg &= (uint8_t)~RB_ADC_START;
        R8_ADC_INT_FLAG = missing_eoc ? 0 : RB_ADC_IF_EOC;
        R16_ADC_DATA = saturated ? FMH_WCH_ADC_MAX : (uint16_t)(2000 + conversions);
        ++conversions;
    }
    return &convert_reg;
}
void ADC_InterBATSampInit(void)
{
    ++init_calls;
    R8_ADC_CFG = RB_ADC_POWER_ON | 2;
    R8_ADC_CHANNEL = 14;
    convert_reg &= (uint8_t)~RB_ADC_PGA_GAIN2;
}
void mDelaymS(uint16_t t)
{
    assert(t == expected_delay && (R8_ADC_CFG & RB_ADC_POWER_ON));
    assert(!conversions);
    ++delay_calls;
}
static void zeroed(fmh_ch592_adc_diag_result *r)
{
    assert(!r->millivolts);
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
        assert(!r->raw[i]);
}
static void restored(void)
{
    assert(R8_ADC_CFG == 0x20 && R8_ADC_CHANNEL == 7 &&
           convert_reg == RB_ADC_PGA_GAIN2);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    const char *test = argv[1];
    fmh_ch592_adc_diag_result r = {{1,1,1,1,1}, 1};
    fmh_wch_battery_calibration cal = {1000, 3000, 1800, 3200, 10};
    fmh_ch592_adc_diag_status want = FMH_ADC_DIAG_CALIBRATED;
    const fmh_wch_battery_calibration *p = &cal;
    R8_ADC_CFG = 0x20;
    R8_ADC_CHANNEL = 7;

    assert(fmh_ch592_adc_diag_run(true, 4, &cal, NULL) == FMH_ADC_DIAG_INVALID_REQUEST);
    assert(fmh_ch592_adc_diag_run(false, 4, &cal, &r) == FMH_ADC_DIAG_INVALID_REQUEST);
    zeroed(&r);
    assert(fmh_ch592_adc_diag_run(true, 0, &cal, &r) == FMH_ADC_DIAG_INVALID_REQUEST);
    assert(fmh_ch592_adc_diag_run(true, 11, &cal, &r) == FMH_ADC_DIAG_INVALID_REQUEST);
    fmh_wch_battery_calibration bad = cal; bad.low_raw = 0;
    assert(fmh_ch592_adc_diag_run(true, 4, &bad, &r) == FMH_ADC_DIAG_INVALID_REQUEST);
    assert(!init_calls && !delay_calls && !conversions);
    restored();

    if (!strcmp(test, "calibrated")) {
        /* expected median 2003 -> 2502 mV */
    } else if (!strcmp(test, "raw-min-delay")) {
        p = NULL; want = FMH_ADC_DIAG_RAW_ONLY; expected_delay = 1;
    } else if (!strcmp(test, "raw-max-delay")) {
        p = NULL; want = FMH_ADC_DIAG_RAW_ONLY; expected_delay = 10;
    } else if (!strcmp(test, "clipped")) {
        saturated = true; want = FMH_ADC_DIAG_CALIBRATION_REJECTED;
    } else if (!strcmp(test, "unstable")) {
        cal.max_spread_raw = 1; want = FMH_ADC_DIAG_CALIBRATION_REJECTED;
    } else if (!strcmp(test, "busy")) {
        R8_ADC_CFG |= RB_ADC_POWER_ON; want = FMH_ADC_DIAG_ACQUISITION_FAILED;
    } else if (!strcmp(test, "timeout")) {
        freeze_after = 3; want = FMH_ADC_DIAG_ACQUISITION_FAILED;
    } else if (!strcmp(test, "missing-eoc")) {
        missing_eoc = true; want = FMH_ADC_DIAG_ACQUISITION_FAILED;
    } else assert(!"Unknown scenario");

    assert(fmh_ch592_adc_diag_run(true, expected_delay, p, &r) == want);
    if (!strcmp(test, "busy")) {
        assert(!init_calls && !delay_calls && !conversions);
        assert(R8_ADC_CFG == (0x20 | RB_ADC_POWER_ON));
    } else {
        assert(init_calls == 1 && delay_calls == 1);
        restored();
    }
    if (want == FMH_ADC_DIAG_ACQUISITION_FAILED) zeroed(&r);
    else {
        assert(conversions == 6);
        for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
            assert(r.raw[i] == (saturated ? FMH_WCH_ADC_MAX : 2001 + i));
        assert(r.millivolts == (want == FMH_ADC_DIAG_CALIBRATED ? 2502 : 0));
    }
    unsigned count = init_calls;
    assert(fmh_ch592_adc_diag_run(true, expected_delay, p, &r) == FMH_ADC_DIAG_ALREADY_ATTEMPTED);
    assert(init_calls == count);
    zeroed(&r);
    puts(test);
    return 0;
}
