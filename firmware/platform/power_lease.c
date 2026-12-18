#include "power_lease.h"
#include <stddef.h>

static bool valid_resource(uint32_t resource)
{
    return resource != 0 && (resource & ~FMH_POWER_ALL) == 0 &&
           (resource & (resource - 1u)) == 0;
}

void fmh_power_init(fmh_power_lease *guard, uint32_t unknown)
{
    if (guard == NULL) return;
    guard->held = 0;
    /* Unknown unsupported flags invalidate the whole initial state. */
    guard->faulted = (unknown & ~FMH_POWER_ALL) != 0 ? FMH_POWER_ALL : unknown;
}

bool fmh_power_acquire(fmh_power_lease *guard, uint32_t resource)
{
    if (guard == NULL || !valid_resource(resource) ||
        ((guard->held | guard->faulted) & resource) != 0) return false;
    guard->held |= resource;
    return true;
}

bool fmh_power_release(fmh_power_lease *guard, uint32_t resource, bool released)
{
    if (guard == NULL || !valid_resource(resource) ||
        (guard->held & resource) == 0) return false;
    guard->held &= ~resource;
    if (!released) guard->faulted |= resource;
    return released;
}

bool fmh_power_recover(fmh_power_lease *guard, uint32_t resource, bool released)
{
    if (guard == NULL || !valid_resource(resource) ||
        (guard->faulted & resource) == 0 || !released ||
        (guard->held & resource) != 0) return false;
    guard->faulted &= ~resource;
    return true;
}

bool fmh_power_can_idle(const fmh_power_lease *guard)
{
    return guard != NULL && (guard->held | guard->faulted) == 0;
}
