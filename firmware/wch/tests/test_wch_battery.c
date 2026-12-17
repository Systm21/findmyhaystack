#include "../wch_battery.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    fmh_wch_battery_calibration cal = {1000, 3000, 1800, 3200, 10};
    uint16_t mv = 0;
    uint16_t samples[] = {2003, 1999, 2000, 1998, 2002};
    assert(fmh_wch_battery_convert(&cal, samples, &mv) && mv == 2500);
    for (unsigned i = 0; i < 5; ++i) samples[i] = 1000;
    assert(fmh_wch_battery_convert(&cal, samples, &mv) && mv == 1800);
    for (unsigned i = 0; i < 5; ++i) samples[i] = 3000;
    assert(fmh_wch_battery_convert(&cal, samples, &mv) && mv == 3200);
    samples[0] = 3001;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv) && mv == 0);
    samples[0] = 2989;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv) && mv == 0);
    samples[0] = 2990;
    assert(fmh_wch_battery_convert(&cal, samples, &mv) && mv == 3200);
    samples[0] = 0;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv));
    samples[0] = FMH_WCH_ADC_MAX;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv));
    assert(!fmh_wch_battery_convert(NULL, samples, &mv));
    assert(!fmh_wch_battery_convert(&cal, NULL, &mv));
    assert(!fmh_wch_battery_convert(&cal, samples, NULL));
    cal.high_raw = cal.low_raw;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv));
    cal.high_raw = FMH_WCH_ADC_MAX;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv));
    cal = (fmh_wch_battery_calibration){1,4094,1,65535,4093};
    for (unsigned i = 0; i < 5; ++i) samples[i] = 4094;
    assert(fmh_wch_battery_convert(&cal, samples, &mv) && mv == 65535);
    cal.high_mv = 1;
    assert(!fmh_wch_battery_convert(&cal, samples, &mv));
    puts("PASS battery calibration, limits, median, stability and invalid inputs");
}
