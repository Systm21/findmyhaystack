#ifndef FMH_POWER_LEASE_H
#define FMH_POWER_LEASE_H
#include <stdbool.h>
#include <stdint.h>

/* Task-context-only guard for independently acquired hardware resources
 * (e.g. diagnostic ADC, flash or bus). A guard does not configure sleep.
 * A caller may allow deep sleep only if all resources are physically
 * confirmed released and no external SDK constraints prohibit sleep. */
typedef struct {
    uint32_t held;
    uint32_t faulted;
} fmh_power_lease;

#define FMH_POWER_ADC   UINT32_C(1)
#define FMH_POWER_FLASH UINT32_C(2)
#define FMH_POWER_BUS   UINT32_C(4)
#define FMH_POWER_ALL   (FMH_POWER_ADC | FMH_POWER_FLASH | FMH_POWER_BUS)

void fmh_power_init(fmh_power_lease *guard, uint32_t unknown);
bool fmh_power_acquire(fmh_power_lease *guard, uint32_t resource);
/* Only call when the driver has confirmed hardware release. False latches
 * a fault until explicit confirmation following driver recovery. */
bool fmh_power_release(fmh_power_lease *guard, uint32_t resource, bool released);
/* Driver recovery must be performed before confirmation. */
bool fmh_power_recover(fmh_power_lease *guard, uint32_t resource, bool released);
bool fmh_power_can_idle(const fmh_power_lease *guard);
#endif
