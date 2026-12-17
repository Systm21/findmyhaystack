#ifndef FMH_NRF52810_PLATFORM_H
#define FMH_NRF52810_PLATFORM_H

/* Nordic S112 adapter uses the shared firmware-to-platform contract. */
#include "../fmh_hal.h"

#define TICK_TIMER_MAX_SECONDS 3600

/* Optional lab build: measured SoC supply in mV, or 0 on failure. */
uint16_t battery_supply_mv(void);

#endif
