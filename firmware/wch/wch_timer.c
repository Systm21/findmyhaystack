/* CH592 TMOS timer adapter. No radio, key or power-register operations. */
#include <stddef.h>
#include <stdint.h>
#include "CH59xBLE_LIB.h"
#include "wch_timer.h"

#define APP_TIMER_EVENT ((tmosEvents)0x0001u)
#define APP_TIMER_MAX_SECONDS 60u /* Existing application scheduling range. */

_Static_assert(SYSTEM_TIME_MICROSEN == 625, "Unexpected TMOS clock unit");
_Static_assert((APP_TIMER_EVENT & SYS_EVENT_MSG) == 0, "Timer event overlaps message event");
_Static_assert(sizeof(tmosTimer) == sizeof(uint32_t), "Unexpected TMOS timer width");

static tmosTaskID timer_task = INVALID_TASK_ID;
static enum { UNREGISTERED, READY, ACTIVE, TERMINATED } state = UNREGISTERED;
static void (*on_tick)(void *);

static tmosEvents process_events(tmosTaskID task, tmosEvents events)
{
    if (task != timer_task || timer_task == INVALID_TASK_ID)
        return 0;

    /* Follow the vendor's cooperative task pattern: consume at most one
     * queued message per dispatch. This dedicated task expects no messages. */
    if (events & SYS_EVENT_MSG) {
        uint8_t *message = tmos_msg_receive(task);
        if (message != NULL)
            (void)tmos_msg_deallocate(message);
    }
    if ((events & APP_TIMER_EVENT) && state == ACTIVE && on_tick != NULL)
        on_tick(NULL);

    /* Only the timer and system message bits belong to this task. Unknown
     * bits are discarded rather than permanently requeued. */
    return 0;
}

fmh_wch_timer_result fmh_wch_timer_init(void)
{
    if (state != UNREGISTERED)
        return FMH_WCH_TIMER_BUSY;
    timer_task = TMOS_ProcessEventRegister(process_events);
    if (timer_task == INVALID_TASK_ID) {
        state = TERMINATED;
        return FMH_WCH_TIMER_SDK_ERROR;
    }
    state = READY;
    return FMH_WCH_TIMER_OK;
}

fmh_wch_timer_result fmh_wch_timer_start(uint32_t seconds, void (*callback)(void *))
{
    if (callback == NULL || seconds == 0 || seconds > APP_TIMER_MAX_SECONDS)
        return FMH_WCH_TIMER_INVALID_ARGUMENT;
    if (state == ACTIVE)
        return FMH_WCH_TIMER_BUSY;
    if (state != READY)
        return FMH_WCH_TIMER_NOT_READY;

    /* Exact integer conversion for whole seconds, bounded before multiplying. */
    const tmosTimer ticks = (tmosTimer)(seconds * (1000000u / SYSTEM_TIME_MICROSEN));
    if (tmos_start_reload_task(timer_task, APP_TIMER_EVENT, ticks) != SUCCESS) {
        state = TERMINATED;
        return FMH_WCH_TIMER_SDK_ERROR;
    }
    on_tick = callback;
    state = ACTIVE;
    return FMH_WCH_TIMER_OK;
}

fmh_wch_timer_result fmh_wch_timer_stop(void)
{
    if (state != ACTIVE)
        return FMH_WCH_TIMER_NOT_READY;
    /* Invalidate the callback before asking the vendor to stop the timer. A
     * delayed or failed SDK operation must never dispatch application work. */
    on_tick = NULL;
    state = TERMINATED;
    if (tmos_stop_task(timer_task, APP_TIMER_EVENT) != SUCCESS)
        return FMH_WCH_TIMER_SDK_ERROR;
    if (tmos_clear_event(timer_task, APP_TIMER_EVENT) != SUCCESS)
        return FMH_WCH_TIMER_SDK_ERROR;
    return FMH_WCH_TIMER_OK;
}
