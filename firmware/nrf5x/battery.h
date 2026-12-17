#ifndef FMH_BATTERY_H
#define FMH_BATTERY_H

#include "battery_model.h"

#ifdef S130
#include "nrf51_battery.h"
#endif

static uint8_t battery_level = FMH_BATTERY_UNKNOWN;

/* Sample at boot and at the scheduled battery update, not at every key change. */
static inline void refreshBatteryLevel(void)
{
#ifdef S130
    battery_level = get_current_level();
#else
    /* The current nRF52 target has no validated ADC measurement implementation. */
    battery_level = FMH_BATTERY_UNKNOWN;
#endif
}

static inline void updateBatteryLevel(uint8_t *data)
{
    data[6] = fmh_battery_status(data[6], battery_level);
}

#endif
