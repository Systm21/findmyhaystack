#ifndef FMH_WCH_TIMER_H
#define FMH_WCH_TIMER_H

#include <stdint.h>

/* Experimental timer service, not wired to the tracker yet. These operations
 * are called from cooperative task context, never an interrupt. Initialize
 * only after the vendor BLE/TMOS stack has completed its initialization.
 * The callback must not block or reenter the timer service. */
typedef enum {
    FMH_WCH_TIMER_OK = 0,
    FMH_WCH_TIMER_INVALID_ARGUMENT,
    FMH_WCH_TIMER_NOT_READY,
    FMH_WCH_TIMER_BUSY,
    FMH_WCH_TIMER_SDK_ERROR
} fmh_wch_timer_result;

fmh_wch_timer_result fmh_wch_timer_init(void);
fmh_wch_timer_result fmh_wch_timer_start(uint32_t seconds, void (*callback)(void *));
/* Terminal stop for this boot: the service never restarts after stopping or
 * a vendor failure, so an old queued timer event cannot hit a new callback. */
fmh_wch_timer_result fmh_wch_timer_stop(void);

#endif
