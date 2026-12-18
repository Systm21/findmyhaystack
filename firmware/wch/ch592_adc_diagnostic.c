#include "CH59x_common.h"
#include "ch592_adc_diagnostic.h"

#if !defined(FMH_CH592_ADC_DIAGNOSTIC) || FMH_CH592_ADC_DIAGNOSTIC != 1
#error "Explicit CH592 ADC diagnostic opt-in required"
#endif

static bool attempted;
static uint16_t delay_ms;

static void settle(void)
{
    /* Pinned vendor mDelaymS invokes mDelayuS(1000) once per millisecond.
     * Even with the slowest documented FREQ_SYS, the inner loop starts with
     * a positive count; no zero-input underflow. Nominal, not measured time. */
    mDelaymS(delay_ms);
}

fmh_ch592_adc_diag_status fmh_ch592_adc_diag_run(bool local_owner_confirmed,
    uint16_t settle_ms, const fmh_wch_battery_calibration *cal,
    fmh_ch592_adc_diag_result *result)
{
    if (!result)
        return FMH_ADC_DIAG_INVALID_REQUEST;
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
        result->raw[i] = 0;
    result->millivolts = 0;
    if (attempted)
        return FMH_ADC_DIAG_ALREADY_ATTEMPTED;
    if (!local_owner_confirmed || settle_ms < 1u || settle_ms > 10u)
        return FMH_ADC_DIAG_INVALID_REQUEST;
    if (cal) {
        /* Use the same validation rules as the converter; no duplicate
         * calibration limits. Synthetic equal low endpoint samples only. */
        uint16_t probe[FMH_WCH_BATTERY_SAMPLES], mv;
        for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
            probe[i] = cal->low_raw;
        if (!fmh_wch_battery_convert(cal, probe, &mv))
            return FMH_ADC_DIAG_INVALID_REQUEST;
    }

    attempted = true;
    delay_ms = settle_ms;
    if (!fmh_wch_battery_lab_read(settle, result->raw))
        return FMH_ADC_DIAG_ACQUISITION_FAILED;
    if (!cal)
        return FMH_ADC_DIAG_RAW_ONLY;
    if (!fmh_wch_battery_convert(cal, result->raw, &result->millivolts))
        return FMH_ADC_DIAG_CALIBRATION_REJECTED;
    return FMH_ADC_DIAG_CALIBRATED;
}
