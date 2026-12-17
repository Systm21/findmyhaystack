#ifndef FMH_WCH_SLEEP_PLAN_H
#define FMH_WCH_SLEEP_PLAN_H
#include <stdint.h>
#include <stdbool.h>

/* All values use one RTC tick domain. The modulus is the number of ticks in
 * one cycle (exclusive upper bound). A shorter-than-half-cycle horizon
 * disambiguates stale deadlines from future deadlines across wraparound.
 */
typedef struct {
    uint32_t modulus;
    uint32_t horizon_ticks;
    uint32_t wake_guard_ticks;
    uint32_t min_sleep_ticks;
    uint32_t max_sleep_ticks;
} fmh_wch_sleep_limits;

typedef struct {
    uint32_t trigger;
    uint32_t sleep_ticks;
} fmh_wch_sleep_plan;

/* Pure qualification helper: no timer writes, IRQ changes or sleep entry.
 * Caller must supply the stack's earliest deadline and fresh RTC value in
 * the same clock domain, and ensure the deadline is within one wrap cycle.
 * Reject if the proposed sleep cannot fit entirely before the deadline.
 * The result expires as soon as the scheduler/RTC advances; do not program
 * hardware from it without atomic revalidation and SDK integration. */
bool fmh_wch_plan_sleep(const fmh_wch_sleep_limits *limits,
    uint32_t now, uint32_t deadline, fmh_wch_sleep_plan *plan);

#endif
