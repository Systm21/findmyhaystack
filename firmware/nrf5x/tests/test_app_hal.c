/* Host-only simulator: no radio or real credentials. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "../fmh_app.h"
#include "../fmh_hal.h"
#include "../fmdn_eid.h"
#include "../battery_model.h"

static unsigned calls_init, calls_start, calls_stop, calls_battery, calls_timer;
static unsigned tick_period;
static void (*on_tick)(void *);
static bool is_google, has_addr, has_data, active;
static int interval;
static unsigned apple_frames, google_frames;
static bool rolling_start_failure, rolling_late_failure;
static unsigned crypto_calls;
static unsigned stop_failures_remaining;
static bool permanent_stop_failure;
static unsigned successful_stops;

void init_ble(void) { assert(++calls_init == 1); }
bool stopAdvertisement(void)
{
    assert(calls_init == 1 && active);
    calls_stop++;
    if (permanent_stop_failure || stop_failures_remaining) {
        if (stop_failures_remaining) --stop_failures_remaining;
        return false;
    }
    successful_stops++;
    active = false;
    has_addr = has_data = false;
    return true;
}
void setMacAddress(uint8_t *addr, bool random_static)
{
    assert(!active && !has_addr && !has_data);
    assert(addr != NULL);
    is_google = random_static;
    has_addr = true;
}
void setAdvertisementData(uint8_t *data, uint8_t len)
{
    assert(!active && has_addr && !has_data && data != NULL);
    assert(len == (is_google ? 29 : 31));
    has_data = true;
}
void startAdvertisement(int ms)
{
    assert(!active && has_addr && has_data);
    assert(calls_start == successful_stops);
    ++calls_start;
    if (is_google) google_frames++; else apple_frames++;
    interval = ms;
    active = true;
}
void tick_timer_start(uint32_t seconds, void (*handler)(void *))
{
    assert(++calls_timer == 1 && handler);
    tick_period = seconds;
    on_tick = handler;
}
void power_manage(void) { /* external platform owns dispatch */ }
uint32_t fmh_hal_clock_load(void) { assert(rolling_start_failure || rolling_late_failure); return 0; }
void fmh_hal_clock_save(uint32_t counter) { (void)counter; abort(); }
uint8_t fmh_hal_battery_level(void) { calls_battery++; return FMH_BATTERY_UNKNOWN; }
int fmdn_compute_eid(const uint8_t eik[FMDN_EIK_LENGTH], uint32_t counter, uint8_t eid[FMDN_EID_LENGTH])
{
    (void)eik; (void)counter;
    assert(rolling_start_failure || rolling_late_failure);
    ++crypto_calls;
    if (rolling_late_failure && crypto_calls == 1) {
        memset(eid, 3, FMDN_EID_LENGTH); /* arbitrary host fixture, never transmitted */
        return 1;
    }
    return 0;
}
static void step(unsigned count)
{
    while (count--) {
        assert(on_tick);
        on_tick(NULL);
        fmh_app_step();
        unsigned starts = calls_start, stops = calls_stop;
        fmh_app_step(); /* no pending timer: no duplicate radio work */
        assert(calls_start == starts && calls_stop == stops);
    }
}
int main(int argc, char **argv)
{
    assert(argc == 2);
    rolling_start_failure = !strcmp(argv[1], "rolling_start_failure");
    rolling_late_failure = !strcmp(argv[1], "rolling_late_failure") ||
                           !strcmp(argv[1], "rolling_stop_failure");
    bool stop_failure = !strcmp(argv[1], "stop_failure");
    bool rolling_stop_failure = !strcmp(argv[1], "rolling_stop_failure");
    permanent_stop_failure = !strcmp(argv[1], "permanent_stop_failure");
    if (stop_failure || rolling_stop_failure) stop_failures_remaining = 2;
    fmh_app_init();
    fmh_app_step();
    assert(calls_init == 1);
    if (!strcmp(argv[1], "blank")) {
        assert(!active && !calls_start && !calls_stop && !calls_timer && !calls_battery);
    } else if (!strcmp(argv[1], "invalid")) {
        assert(!active && !calls_start && !calls_stop && !calls_timer && !calls_battery);
        fmh_app_step();
        assert(!calls_start);
    } else if (rolling_start_failure) {
        assert(crypto_calls == 1 && !active && !calls_start && !calls_stop && !calls_timer);
    } else if (rolling_late_failure) {
        assert(crypto_calls == 1 && active && calls_start == 1 && tick_period == 60);
        step(18);
        if (rolling_stop_failure) {
            assert(active && calls_start == 1 && calls_stop == 1);
            step(1);
            assert(active && calls_start == 1 && calls_stop == 2);
            step(1);
            assert(!active && calls_start == 1 && calls_stop == 3);
        } else {
            assert(!active && calls_start == 1 && calls_stop == 1);
        }
        unsigned stops = calls_stop;
        step(100);
        assert(crypto_calls == 2 && !active && calls_start == 1 && calls_stop == stops);
        return 0;
    } else if (!strcmp(argv[1], "apple")) {
        assert(active && calls_start == 1 && apple_frames == 1 && interval == 5000);
        assert(calls_timer == 1 && tick_period == 60 && calls_battery == 1);
        step(1439);
        assert(calls_start == 1 && calls_battery == 1);
        step(1);
        assert(calls_start == 2 && calls_battery == 2);
    } else if (!strcmp(argv[1], "apple_two")) {
        assert(active && apple_frames == 1 && tick_period == 60);
        step(29);
        assert(apple_frames == 1);
        step(1);
        assert(apple_frames == 2 && calls_battery == 1);
    } else if (!strcmp(argv[1], "google")) {
        assert(active && google_frames == 1 && interval == 2000);
        assert(!calls_timer && !calls_battery);
    } else if (stop_failure || permanent_stop_failure) {
        assert(active && calls_start == 1 && apple_frames == 1 && !calls_stop);
        step(1);
        assert(active && calls_start == 1 && calls_stop == 1 && google_frames == 0);
        step(1);
        assert(active && calls_start == 1 && calls_stop == 2 && google_frames == 0);
        step(1);
        if (permanent_stop_failure) {
            assert(active && calls_start == 1 && calls_stop == 3);
            step(10);
            assert(active && calls_start == 1 && calls_stop == 13 && !successful_stops);
        } else {
            assert(!active && calls_start == 1 && calls_stop == 3 && successful_stops == 1);
            step(10);
            assert(!active && calls_start == 1 && calls_stop == 3);
        }
        return 0;
    } else if (!strcmp(argv[1], "dual")) {
        assert(active && apple_frames == 1 && interval == 1000);
        assert(calls_timer == 1 && tick_period == 10 && calls_battery == 1);
        step(1);
        assert(google_frames == 1 && is_google && interval == 1000);
        step(1);
        assert(apple_frames == 2 && !is_google && interval == 1000);
    } else {
        abort();
    }
    assert(calls_start == successful_stops + (active ? 1u : 0u));
    return 0;
}
