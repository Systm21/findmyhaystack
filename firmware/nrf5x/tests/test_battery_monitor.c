#include <assert.h>
#include "../battery.h"

static uint16_t fake_voltage;
static unsigned reads;

uint8_t fmh_hal_battery_level(void)
{
    ++reads;
    return fake_voltage == 0 ? FMH_BATTERY_UNKNOWN : fmh_battery_percent(fake_voltage);
}

int main(void)
{
    uint8_t packet[31] = {0};
    updateBatteryLevel(packet);
    assert(packet[6] == 0);
    assert(reads == 0);

    fake_voltage = 2400;
    refreshBatteryLevel();
    updateBatteryLevel(packet);
    assert(packet[6] == 0xA0);
    assert(reads == 1);
    updateBatteryLevel(packet);
    assert(reads == 1); /* Uses cached reading. */

    fake_voltage = 0;
    refreshBatteryLevel();
    updateBatteryLevel(packet);
    assert(packet[6] == 0);
    assert(reads == 2);
    return 0;
}
