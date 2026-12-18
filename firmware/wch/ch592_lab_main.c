/*
 * Non-radio CH592 laboratory link qualification. Only synthetic inputs.
 * No ADC, RTC, sleep-entry, clock, GPIO, UART, BLE, flash or DataFlash access.
 * The pinned vendor reset handler performs its normal startup before main.
 * The RAM status word is the sole output. Never deploy this idle-loop test.
 */
#include "wch_battery.h"
#include "wch_sleep_plan.h"
#include "../platform/power_lease.h"

/* Debugger diagnostic word: 0 before startup, 0x4c4142ff while evaluating,
 * 0x4c414200 + failure mask (bits 0..6) when evaluation is complete.
 * This is not a hardware or power-consumption measurement. */
volatile uint32_t fmh_ch592_lab_status;

static uint32_t selftest(void)
{
    uint32_t failed = 0;
    const fmh_wch_battery_calibration cal = {1000, 3000, 1800, 3200, 10};
    uint16_t samples[FMH_WCH_BATTERY_SAMPLES] = {2003, 1999, 2000, 1998, 2002};
    uint16_t mv = 0;
    if (!fmh_wch_battery_convert(&cal, samples, &mv) || mv != 2500)
        failed |= 1u << 0;
    samples[0] = FMH_WCH_ADC_MAX;
    if (fmh_wch_battery_convert(&cal, samples, &mv) || mv != 0)
        failed |= 1u << 1;
    samples[0] = 2011;
    if (fmh_wch_battery_convert(&cal, samples, &mv) || mv != 0)
        failed |= 1u << 2;

    /* Measured board timing is intentionally not assumed: these are synthetic
     * scheduling values in the pinned RTC modulus. */
    const fmh_wch_sleep_limits limits = {0xA8C00000u, 1920000u, 51u, 32u, 1920000u};
    fmh_wch_sleep_plan plan = {0, 0};
    if (!fmh_wch_plan_sleep(&limits, limits.modulus - 100, 51, &plan)
        || plan.trigger != 0 || plan.sleep_ticks != 100)
        failed |= 1u << 3;
    if (!fmh_wch_plan_sleep(&limits, 0, 83, &plan)
        || plan.trigger != 32 || plan.sleep_ticks != 32)
        failed |= 1u << 4;
    if (fmh_wch_plan_sleep(&limits, 100, 99, &plan)
        || plan.trigger != 0 || plan.sleep_ticks != 0)
        failed |= 1u << 5;
    fmh_power_lease guard;
    fmh_power_init(&guard, 0);
    if (!fmh_power_acquire(&guard, FMH_POWER_ADC) ||
        fmh_power_can_idle(&guard) ||
        fmh_power_release(&guard, FMH_POWER_ADC, false) ||
        fmh_power_can_idle(&guard) ||
        !fmh_power_recover(&guard, FMH_POWER_ADC, true) ||
        !fmh_power_can_idle(&guard))
        failed |= 1u << 6;
    return failed;
}

int main(void)
{
    fmh_ch592_lab_status = 0x4c4142ffu;
    uint32_t failed = selftest();
    fmh_ch592_lab_status = 0x4c414200u | failed;
#ifdef FMH_CH592_HOST_TEST
    /* Host-only exit code: run the very same synthetic fixtures in CI. */
    return failed ? 1 : 0;
#else
    /* No sleeping, clocks or hardware writes here. Link-only qualification!
     * A non-returning loop is required because the vendor reset handler
     * enters main via mret rather than a C runtime call. */
    for (;;) {
    }
#endif
}
