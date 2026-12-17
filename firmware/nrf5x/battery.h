#ifndef FMH_BATTERY_H
#define FMH_BATTERY_H

#include "battery_model.h"
#include "fmh_hal.h"

static uint8_t battery_level = FMH_BATTERY_UNKNOWN;

/* Sample at boot and at the scheduled battery update, not at every key change. */
static inline void refreshBatteryLevel(void)
{
    battery_level = fmh_hal_battery_level();
}

static inline void updateBatteryLevel(uint8_t *data)
{
    data[6] = fmh_battery_status(data[6], battery_level);
}

#endif
