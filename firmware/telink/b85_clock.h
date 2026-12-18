#ifndef FMH_B85_CLOCK_H
#define FMH_B85_CLOCK_H
#include <stdbool.h>
#include <stdint.h>

/* Read-only B85 system timer adapter for awake laboratory diagnostics.
 * Call after vendor startup initializes the board. No assumption of clock
 * continuity across power transitions; no interrupts or register writes. */
#include "b85_clock_raw.h"
bool fmh_b85_ms_to_ticks(uint32_t milliseconds, uint32_t *ticks);
#endif
