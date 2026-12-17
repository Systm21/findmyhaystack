#include "wch_sleep_plan.h"

bool fmh_wch_plan_sleep(const fmh_wch_sleep_limits *limits,
    uint32_t now, uint32_t deadline, fmh_wch_sleep_plan *plan)
{
    if (!plan) return false;
    *plan = (fmh_wch_sleep_plan){0};
    if (!limits || limits->modulus < 3u ||
        now >= limits->modulus || deadline >= limits->modulus ||
        !limits->horizon_ticks ||
        limits->horizon_ticks > (limits->modulus - 1u) / 2u ||
        !limits->wake_guard_ticks || limits->wake_guard_ticks >= limits->horizon_ticks ||
        !limits->min_sleep_ticks || limits->min_sleep_ticks > limits->max_sleep_ticks ||
        limits->max_sleep_ticks >= limits->modulus)
        return false;

    /* Subtract safely; never add two potentially large absolute tick values. */
    uint32_t ahead = deadline >= now ? deadline - now : limits->modulus - now + deadline;
    if (ahead > limits->horizon_ticks || ahead <= limits->wake_guard_ticks)
        return false;
    uint32_t sleep = ahead - limits->wake_guard_ticks;
    if (sleep < limits->min_sleep_ticks || sleep > limits->max_sleep_ticks)
        return false;
    plan->trigger = deadline >= limits->wake_guard_ticks ?
        deadline - limits->wake_guard_ticks :
        limits->modulus - (limits->wake_guard_ticks - deadline);
    plan->sleep_ticks = sleep;
    return true;
}
