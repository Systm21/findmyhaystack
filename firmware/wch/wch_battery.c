#include "wch_battery.h"

bool fmh_wch_battery_convert(const fmh_wch_battery_calibration *cal,
    const uint16_t samples[FMH_WCH_BATTERY_SAMPLES], uint16_t *mv)
{
    if (!mv) return false;
    *mv = 0;
    if (!cal || !samples || !cal->low_raw || cal->high_raw >= FMH_WCH_ADC_MAX ||
        cal->high_raw <= cal->low_raw || !cal->low_mv ||
        cal->high_mv <= cal->low_mv || !cal->max_spread_raw ||
        cal->max_spread_raw > cal->high_raw - cal->low_raw)
        return false;

    uint16_t sorted[FMH_WCH_BATTERY_SAMPLES];
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i) {
        uint16_t v = samples[i];
        if (v < cal->low_raw || v > cal->high_raw) return false;
        unsigned j = i;
        while (j && sorted[j - 1] > v) {
            sorted[j] = sorted[j - 1];
            --j;
        }
        sorted[j] = v;
    }
    if (sorted[FMH_WCH_BATTERY_SAMPLES - 1] - sorted[0] > cal->max_spread_raw)
        return false;
    uint32_t span = (uint32_t)cal->high_raw - cal->low_raw;
    uint32_t delta = (uint32_t)sorted[FMH_WCH_BATTERY_SAMPLES / 2] - cal->low_raw;
    uint32_t rise = (uint32_t)cal->high_mv - cal->low_mv;
    *mv = (uint16_t)(cal->low_mv + (delta * rise + span / 2u) / span);
    return true;
}
