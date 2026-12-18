#include "tick_deadline.h"
#define HALF_WRAP UINT32_C(0x80000000)

void fmh_tick_invalidate(fmh_tick_deadline *timer)
{
    if (timer) *timer = (fmh_tick_deadline){0};
}

bool fmh_tick_arm(fmh_tick_deadline *timer, uint32_t now, uint32_t interval)
{
    if (!timer) return false;
    fmh_tick_invalidate(timer);
    if (!interval || interval >= HALF_WRAP) return false;
    timer->started = timer->last = now;
    timer->interval = interval;
    timer->armed = true;
    return true;
}

fmh_tick_result fmh_tick_poll(fmh_tick_deadline *timer, uint32_t now)
{
    if (!timer || !timer->armed) return FMH_TICK_INVALID;
    uint32_t step = now - timer->last;
    uint32_t elapsed = now - timer->started;
    /* A step beyond half-wrap is ambiguous (e.g. stale/reversed time).
     * Elapsed is also ambiguous if the caller overshoots half-wrap. */
    if (step >= HALF_WRAP || elapsed >= HALF_WRAP) {
        fmh_tick_invalidate(timer);
        return FMH_TICK_INVALID;
    }
    if (elapsed >= timer->interval) {
        fmh_tick_invalidate(timer);
        return FMH_TICK_EXPIRED;
    }
    timer->last = now;
    return FMH_TICK_WAITING;
}
