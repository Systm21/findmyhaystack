#ifndef FMH_BATTERY_MODEL_H
#define FMH_BATTERY_MODEL_H

#include <stdint.h>

#define FMH_BATTERY_UNKNOWN 255u
#define FMH_BATTERY_MASK 0xC0u
#define FMH_BATTERY_SUPPORT 0x20u

/* A coarse voltage-based estimate, not a measured state of charge. */
static inline uint8_t fmh_battery_percent(uint16_t millivolts)
{
    if (millivolts <= 1800u)
        return 0;
    if (millivolts >= 3000u)
        return 100;
    return (uint8_t)(((uint32_t)(millivolts - 1800u) * 100u) / 1200u);
}

/* Never advertise battery support for an unavailable reading. Preserve other flags. */
static inline uint8_t fmh_battery_status(uint8_t status, uint8_t level)
{
    status &= (uint8_t)~(FMH_BATTERY_MASK | FMH_BATTERY_SUPPORT);
    if (level > 100u)
        return status;
    status |= FMH_BATTERY_SUPPORT;
    if (level <= 30u)
        status |= 0xC0u;
    else if (level <= 50u)
        status |= 0x80u;
    else if (level <= 80u)
        status |= 0x40u;
    return status;
}

#endif
