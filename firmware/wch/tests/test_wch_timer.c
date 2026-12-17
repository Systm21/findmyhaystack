/* Host-only fake TMOS implementation. Never talks to a device. */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "CH59xBLE_LIB.h"
#include "../wch_timer.h"

static pTaskEventHandlerFn handler;
static tmosTaskID registered_id = 5;
static bStatus_t start_result, stop_result, clear_result;
static unsigned registrations, starts, stops, clears, callbacks, receives, frees;
static tmosTimer last_ticks;
static tmosEvents last_event;
static uint8_t message;
static uint8_t *queued_message;

tmosTaskID TMOS_ProcessEventRegister(pTaskEventHandlerFn callback)
{
    ++registrations;
    handler = callback;
    return registered_id;
}

bStatus_t tmos_start_reload_task(tmosTaskID task, tmosEvents event, tmosTimer ticks)
{
    assert(task == registered_id);
    assert(event != 0 && !(event & SYS_EVENT_MSG));
    last_event = event;
    last_ticks = ticks;
    ++starts;
    return start_result;
}

bStatus_t tmos_stop_task(tmosTaskID task, tmosEvents event)
{
    assert(task == registered_id && event == last_event);
    ++stops;
    return stop_result;
}

bStatus_t tmos_clear_event(tmosTaskID task, tmosEvents event)
{
    assert(task == registered_id && event == last_event);
    ++clears;
    return clear_result;
}

uint8_t *tmos_msg_receive(tmosTaskID task)
{
    assert(task == registered_id);
    ++receives;
    uint8_t *result = queued_message;
    queued_message = NULL;
    return result;
}

bStatus_t tmos_msg_deallocate(uint8_t *ptr)
{
    assert(ptr == &message);
    ++frees;
    return SUCCESS;
}

static void tick(void *context)
{
    assert(context == NULL);
    ++callbacks;
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    const char *scenario = argv[1];
    assert(fmh_wch_timer_start(1, tick) == FMH_WCH_TIMER_NOT_READY);
    if (!strcmp(scenario, "registration_failure")) {
        registered_id = INVALID_TASK_ID;
        assert(fmh_wch_timer_init() == FMH_WCH_TIMER_SDK_ERROR);
        assert(fmh_wch_timer_init() == FMH_WCH_TIMER_BUSY);
        assert(fmh_wch_timer_start(10, tick) == FMH_WCH_TIMER_NOT_READY);
        assert(registrations == 1 && starts == 0);
        return 0;
    }
    assert(fmh_wch_timer_init() == FMH_WCH_TIMER_OK);
    assert(fmh_wch_timer_init() == FMH_WCH_TIMER_BUSY);
    assert(registrations == 1);
    assert(fmh_wch_timer_start(0, tick) == FMH_WCH_TIMER_INVALID_ARGUMENT);
    assert(fmh_wch_timer_start(61, tick) == FMH_WCH_TIMER_INVALID_ARGUMENT);
    assert(fmh_wch_timer_start(UINT32_MAX, tick) == FMH_WCH_TIMER_INVALID_ARGUMENT);
    assert(fmh_wch_timer_start(1, NULL) == FMH_WCH_TIMER_INVALID_ARGUMENT);
    assert(starts == 0);
    if (!strcmp(scenario, "start_failure")) {
        start_result = NO_TIMER_AVAIL;
        assert(fmh_wch_timer_start(10, tick) == FMH_WCH_TIMER_SDK_ERROR);
        assert(last_ticks == 16000 && starts == 1);
        assert(handler(registered_id, last_event) == 0);
        assert(callbacks == 0);
        assert(fmh_wch_timer_start(10, tick) == FMH_WCH_TIMER_NOT_READY);
        return 0;
    }
    uint32_t seconds = 60;
    if (!strcmp(scenario, "one_second")) seconds = 1;
    else if (!strcmp(scenario, "two_seconds")) seconds = 2;
    else if (!strcmp(scenario, "ten_seconds")) seconds = 10;
    assert(fmh_wch_timer_start(seconds, tick) == FMH_WCH_TIMER_OK);
    assert(last_ticks == seconds * 1600 && starts == 1);
    assert(fmh_wch_timer_start(10, tick) == FMH_WCH_TIMER_BUSY);
    assert(handler(registered_id + 1, last_event) == 0 && callbacks == 0);
    assert(handler(registered_id, 0x0040) == 0 && callbacks == 0);
    queued_message = &message;
    assert(handler(registered_id, SYS_EVENT_MSG | last_event) == 0);
    assert(receives == 1 && frees == 1 && callbacks == 1);
    assert(handler(registered_id, last_event) == 0 && callbacks == 2);
    if (!strcmp(scenario, "stop_failure"))
        stop_result = INVALID_TASK;
    else if (!strcmp(scenario, "clear_failure"))
        clear_result = INVALID_TASK;
    else
        assert(!strcmp(scenario, "normal") || !strcmp(scenario, "one_second") ||
               !strcmp(scenario, "two_seconds") || !strcmp(scenario, "ten_seconds"));
    assert(fmh_wch_timer_stop() == ((stop_result || clear_result) ? FMH_WCH_TIMER_SDK_ERROR : FMH_WCH_TIMER_OK));
    assert(stops == 1 && clears == (stop_result ? 0u : 1u));
    assert(handler(registered_id, last_event) == 0 && callbacks == 2);
    assert(fmh_wch_timer_start(10, tick) == FMH_WCH_TIMER_NOT_READY);
    return 0;
}
