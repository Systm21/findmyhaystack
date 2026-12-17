/* Compile-only qualification of the SDK configuration, not a BLE target. */
#include "HAL.h"
#include "wch_sleep_plan.h"

_Static_assert(HAL_SLEEP == TRUE, "SDK sleep callback must be enabled for this check");
_Static_assert(DCDC_ENABLE == FALSE, "DCDC requires board-specific electrical review");
_Static_assert(TEM_SAMPLE == TRUE, "Keep SDK temperature calibration");
_Static_assert(BLE_CALIBRATION_ENABLE == TRUE, "Keep periodic RF/clock calibration");
_Static_assert(HAL_LED == FALSE && HAL_KEY == FALSE, "No lab UI polling");
_Static_assert(DEBUG == 0, "Do not wait for a debug UART before SDK sleep");
_Static_assert(RTC_MAX_COUNT == 0xA8C00000u, "Unexpected RTC cycle");
_Static_assert(CLK_OSC32K == 0 || CLK_OSC32K == 1, "Unqualified clock choice");
_Static_assert(FREQ_RTC == (CLK_OSC32K ? 32000 : 32768), "Unexpected RTC frequency");
_Static_assert(FREQ_RTC == CAB_LSIFQ, "HAL and peripheral driver clock mismatch");

/* The vendor macros are timing defaults, not measured margins. Expose a
 * hypothetical <=60-second horizon for offline qualification only. Do not
 * install this function as the SDK idle callback. */
bool fmh_wch_sdk_lab_sleep_plan(uint32_t now, uint32_t deadline,
    fmh_wch_sleep_plan *plan)
{
    const fmh_wch_sleep_limits limits = {
        RTC_MAX_COUNT, 60u * FREQ_RTC,
        WAKE_UP_RTC_MAX_TIME, SLEEP_RTC_MIN_TIME, SLEEP_RTC_MAX_TIME
    };
    return fmh_wch_plan_sleep(&limits, now, deadline, plan);
}
