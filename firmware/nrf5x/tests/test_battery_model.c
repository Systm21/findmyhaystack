#include <assert.h>
#include "../battery_model.h"
#include "../battery.h"

uint8_t fmh_hal_battery_level(void)
{
    return FMH_BATTERY_UNKNOWN;
}

int main(void)
{
    assert(fmh_saadc_to_mv(-1) == 0);
    assert(fmh_saadc_to_mv(0) == 0);
    assert(fmh_saadc_to_mv(2048) == 1800);
    assert(fmh_saadc_to_mv(3413) == 3000);
    assert(fmh_saadc_to_mv(4095) == 3599);
    assert(fmh_saadc_to_mv(4096) == 0);
    assert(fmh_battery_percent(0) == 0);
    assert(fmh_battery_percent(1799) == 0);
    assert(fmh_battery_percent(1800) == 0);
    assert(fmh_battery_percent(2400) == 50);
    assert(fmh_battery_percent(3000) == 100);
    assert(fmh_battery_percent(3300) == 100);
    assert(fmh_battery_percent(65535) == 100);

    /* Thresholds, stale status bits, and preservation of unrelated lower bits. */
    const uint8_t previous = 0xFF;
    assert(fmh_battery_status(previous, 100) == 0x3F);
    assert(fmh_battery_status(previous, 81) == 0x3F);
    assert(fmh_battery_status(previous, 80) == 0x7F);
    assert(fmh_battery_status(previous, 51) == 0x7F);
    assert(fmh_battery_status(previous, 50) == 0xBF);
    assert(fmh_battery_status(previous, 31) == 0xBF);
    assert(fmh_battery_status(previous, 30) == 0xFF);
    assert(fmh_battery_status(previous, 0) == 0xFF);
    assert(fmh_battery_status(previous, FMH_BATTERY_UNKNOWN) == 0x1F);
    assert(fmh_battery_status(previous, 101) == 0x1F);

    uint8_t packet[31] = {0};
    packet[6] = previous;
    refreshBatteryLevel();
    updateBatteryLevel(packet);
    assert(packet[6] == 0x1F);
    return 0;
}
