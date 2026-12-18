#ifndef FMH_CH592_INTEGRATED_OWNER_H
#define FMH_CH592_INTEGRATED_OWNER_H
#include <stdbool.h>
#include <stdint.h>

/* Test-only, one-shot input gate. Feed samples at nominal 10 ms intervals;
 * the independent physical cutoff is required. No radio commands here. */
typedef enum {
    FMH_OWNER_WAIT_RELEASE = 0, FMH_OWNER_WAIT_PRESS,
    FMH_OWNER_STARTED, FMH_OWNER_LOCKED
} fmh_owner_state;
typedef enum {FMH_OWNER_NO_ACTION, FMH_OWNER_START, FMH_OWNER_CANCEL} fmh_owner_action;
typedef struct { fmh_owner_state state; uint8_t count; } fmh_owner_gate;
fmh_owner_action fmh_owner_sample(fmh_owner_gate *gate, bool start, bool stop);
#endif
