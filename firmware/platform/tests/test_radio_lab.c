#include "radio_lab.h"
#include <assert.h>
#include <stdio.h>

#define STEP(e, token, ms) fmh_radio_lab_step(&lab, (e), (token), (ms))
#define EXPECT(a, k, t) do { \
    fmh_radio_lab_action result_ = (a); \
    assert(result_.kind == (k)); \
    assert(result_.token == (t)); \
} while (0)

static void test_one_shot_session(void)
{
    fmh_radio_lab lab = {0};
    EXPECT(fmh_radio_lab_init(&lab, 10), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 11), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 42, 12), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 13), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_READY_OFF);
    assert(fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 100), FMH_RADIO_LAB_START_NEUTRAL, 2);
    assert(lab.state == FMH_RADIO_LAB_START_PENDING);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 101), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, 200), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_ACTIVE);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 5099), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 5100), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 5101), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 3, 5102), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOPPED);
    assert(fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 5103), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 12000), FMH_RADIO_LAB_NO_ACTION, 0);
}

static void test_owner_stop_during_start(void)
{
    fmh_radio_lab lab = {0};
    EXPECT(fmh_radio_lab_init(&lab, 0), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 1), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 2), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 3), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, 4), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOP_PENDING);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 5), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 3, 6), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOPPED);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, 7), FMH_RADIO_LAB_STOP_AND_FENCE, 4);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    assert(lab.fault);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 4, 8), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_FAULT_OFF);
    assert(fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 9), FMH_RADIO_LAB_NO_ACTION, 0);
}

static void test_owner_stop_before_or_during_active(void)
{
    fmh_radio_lab lab = {0};
    EXPECT(fmh_radio_lab_init(&lab, 0), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 1), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 2), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOPPED);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 3), FMH_RADIO_LAB_NO_ACTION, 0);
    /* Simulate a new independently secured test fixture. */
    EXPECT(fmh_radio_lab_init(&lab, 10), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 11), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 12), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOPPED);
    EXPECT(fmh_radio_lab_init(&lab, 20), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 21), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 22), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, 23), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 24), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 25), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 3, 26), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_STOPPED);
}

static void test_deadlines_and_physical_shutdown(void)
{
    fmh_radio_lab lab = {0};
    EXPECT(fmh_radio_lab_init(&lab, 0), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    /* Matching callback at the exact timeout does not confer safety. */
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 1000),
           FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    assert(lab.state == FMH_RADIO_LAB_FAULT_UNKNOWN);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 1001), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_SHUTDOWN, 0, 1002), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    EXPECT(STEP(FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED, 0, 1003), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(lab.state == FMH_RADIO_LAB_FAULT_OFF);
    assert(fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 1004), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(fmh_radio_lab_init(&lab, 0), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 1), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 2), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, 1002), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    assert(lab.fault);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 2002), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
}

static void test_rejections_wrong_events_and_clock_failure(void)
{
    fmh_radio_lab lab = {0};
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 0), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    EXPECT(fmh_radio_lab_init(&lab, 0), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_SDK_FAILURE, 1, 1), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED, 0, 2), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(fmh_radio_lab_init(&lab, 10), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 11), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 12), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_SDK_FAILURE, 2, 13), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    EXPECT(STEP(FMH_RADIO_LAB_SDK_FAILURE, 3, 14), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    EXPECT(STEP(FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED, 0, 15), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(fmh_radio_lab_init(&lab, 20), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 21), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 22), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 1, 23), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 88, 24), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    EXPECT(STEP(FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED, 0, 25), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(fmh_radio_lab_init(&lab, 30), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, 31), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, 32), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, 31), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    EXPECT(STEP(FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED, 0, 1), FMH_RADIO_LAB_NO_ACTION, 0);
    assert(fmh_radio_lab_off_confirmed(&lab));
}

static void test_clock_limit_and_invalid_inputs(void)
{
    fmh_radio_lab lab = {0};
    const uint64_t base = UINT64_MAX - UINT64_C(10000);
    EXPECT(fmh_radio_lab_init(&lab, base), FMH_RADIO_LAB_STOP_AND_FENCE, 1);
    EXPECT(STEP(FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED, 1, base + 1), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_OWNER_START, 0, base + 2), FMH_RADIO_LAB_START_NEUTRAL, 2);
    EXPECT(STEP(FMH_RADIO_LAB_START_CONFIRMED, 2, base + 3), FMH_RADIO_LAB_NO_ACTION, 0);
    EXPECT(STEP(FMH_RADIO_LAB_POLL, 0, base + 5002), FMH_RADIO_LAB_STOP_AND_FENCE, 3);
    EXPECT(STEP((fmh_radio_lab_event)99, 0, base + 5003), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    assert(!fmh_radio_lab_off_confirmed(&lab));
    assert(!fmh_radio_lab_off_confirmed(NULL));
    EXPECT(fmh_radio_lab_init(NULL, 0), FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
}

int main(void)
{
    test_one_shot_session();
    test_owner_stop_during_start();
    test_owner_stop_before_or_during_active();
    test_deadlines_and_physical_shutdown();
    test_rejections_wrong_events_and_clock_failure();
    test_clock_limit_and_invalid_inputs();
    puts("radio_lab: six test groups passed");
    return 0;
}
