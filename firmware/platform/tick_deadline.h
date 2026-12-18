#ifndef FMH_TICK_DEADLINE_H
#define FMH_TICK_DEADLINE_H
#include <stdbool.h>
#include <stdint.h>

/* Generic one-shot laboratory timer. The counter must be continuously
 * running, increment modulo 2^32, and sampled at least once per half-wrap.
 * Explicitly invalidate on sleep/reset/clock reconfiguration if continuity
 * is not established. Not a scheduler, RTC, interrupt or radio interface. */
typedef struct {
    uint32_t started;
    uint32_t interval;
    uint32_t last;
    bool armed;
} fmh_tick_deadline;

typedef enum {
    FMH_TICK_INVALID,
    FMH_TICK_WAITING,
    FMH_TICK_EXPIRED
} fmh_tick_result;

bool fmh_tick_arm(fmh_tick_deadline *timer, uint32_t now, uint32_t interval);
fmh_tick_result fmh_tick_poll(fmh_tick_deadline *timer, uint32_t now);
void fmh_tick_invalidate(fmh_tick_deadline *timer);
#endif
