#include "../wch_ble_lab_state.h"

#include <assert.h>
#include <stddef.h>
#include <stdio.h>

/* Explicit table serves as an independent oracle for every state/event pair. */
typedef struct {
    fmh_wch_ble_lab_state state;
    bool accepted;
} expected_transition;

#define ACCEPT(next) { next, true }
#define REJECT(current) { current, false }
#define BAD_OBSERVATION REJECT(FMH_BLE_LAB_FAULT)
#define FAULT ACCEPT(FMH_BLE_LAB_FAULT)

static const fmh_wch_ble_lab_state states[] = {
    FMH_BLE_LAB_WAIT_READY, FMH_BLE_LAB_READY, FMH_BLE_LAB_START_PENDING,
    FMH_BLE_LAB_ACTIVE, FMH_BLE_LAB_STOP_PENDING, FMH_BLE_LAB_STOPPED,
    FMH_BLE_LAB_FAULT
};

static const fmh_wch_ble_lab_event events[] = {
    FMH_BLE_LAB_ROLE_READY, FMH_BLE_LAB_REQUEST_START,
    FMH_BLE_LAB_OBSERVED_STARTED, FMH_BLE_LAB_REQUEST_STOP,
    FMH_BLE_LAB_OBSERVED_STOPPED, FMH_BLE_LAB_FAILURE, FMH_BLE_LAB_TIMEOUT
};

static const expected_transition expected[7][7] = {
    /* WAIT_READY */
    {
        ACCEPT(FMH_BLE_LAB_READY), REJECT(FMH_BLE_LAB_WAIT_READY),
        BAD_OBSERVATION, REJECT(FMH_BLE_LAB_WAIT_READY),
        BAD_OBSERVATION, FAULT, FAULT
    },
    /* READY */
    {
        BAD_OBSERVATION, ACCEPT(FMH_BLE_LAB_START_PENDING), BAD_OBSERVATION,
        REJECT(FMH_BLE_LAB_READY), BAD_OBSERVATION, FAULT, FAULT
    },
    /* START_PENDING */
    {
        BAD_OBSERVATION, REJECT(FMH_BLE_LAB_START_PENDING),
        ACCEPT(FMH_BLE_LAB_ACTIVE), REJECT(FMH_BLE_LAB_START_PENDING),
        BAD_OBSERVATION, FAULT, FAULT
    },
    /* ACTIVE */
    {
        BAD_OBSERVATION, REJECT(FMH_BLE_LAB_ACTIVE), BAD_OBSERVATION,
        ACCEPT(FMH_BLE_LAB_STOP_PENDING), BAD_OBSERVATION, FAULT, FAULT
    },
    /* STOP_PENDING */
    {
        BAD_OBSERVATION, REJECT(FMH_BLE_LAB_STOP_PENDING), BAD_OBSERVATION,
        REJECT(FMH_BLE_LAB_STOP_PENDING), ACCEPT(FMH_BLE_LAB_STOPPED),
        FAULT, FAULT
    },
    /* STOPPED: a contradictory late start or hardware failure invalidates
     * the prior stopped observation, but no command can initiate a restart. */
    {
        REJECT(FMH_BLE_LAB_STOPPED), REJECT(FMH_BLE_LAB_STOPPED),
        BAD_OBSERVATION, REJECT(FMH_BLE_LAB_STOPPED),
        REJECT(FMH_BLE_LAB_STOPPED), FAULT, REJECT(FMH_BLE_LAB_STOPPED)
    },
    /* FAULT: absorbing; no callback, request or timeout can clear it. */
    {
        REJECT(FMH_BLE_LAB_FAULT), REJECT(FMH_BLE_LAB_FAULT),
        REJECT(FMH_BLE_LAB_FAULT), REJECT(FMH_BLE_LAB_FAULT),
        REJECT(FMH_BLE_LAB_FAULT), REJECT(FMH_BLE_LAB_FAULT),
        REJECT(FMH_BLE_LAB_FAULT)
    }
};

static void check_step(fmh_wch_ble_lab *lab, fmh_wch_ble_lab_event event,
                       bool accepted, fmh_wch_ble_lab_state next)
{
    assert(fmh_wch_ble_lab_step(lab, event) == accepted);
    assert(lab->state == next);
}

static void test_lifecycle(void)
{
    fmh_wch_ble_lab lab = {0};
    assert(lab.state == FMH_BLE_LAB_WAIT_READY);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, false, FMH_BLE_LAB_WAIT_READY);
    check_step(&lab, FMH_BLE_LAB_ROLE_READY, true, FMH_BLE_LAB_READY);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, true, FMH_BLE_LAB_START_PENDING);
    /* Requests are never evidence of a hardware state transition. */
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, false, FMH_BLE_LAB_START_PENDING);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, true, FMH_BLE_LAB_ACTIVE);
    check_step(&lab, FMH_BLE_LAB_REQUEST_STOP, true, FMH_BLE_LAB_STOP_PENDING);
    check_step(&lab, FMH_BLE_LAB_REQUEST_STOP, false, FMH_BLE_LAB_STOP_PENDING);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STOPPED, true, FMH_BLE_LAB_STOPPED);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, false, FMH_BLE_LAB_STOPPED);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STOPPED, false, FMH_BLE_LAB_STOPPED);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, false, FMH_BLE_LAB_FAULT);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STOPPED, false, FMH_BLE_LAB_FAULT);
}

static void test_failure_sequences(void)
{
    fmh_wch_ble_lab lab = {0};
    check_step(&lab, FMH_BLE_LAB_ROLE_READY, true, FMH_BLE_LAB_READY);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, true, FMH_BLE_LAB_START_PENDING);
    /* Timeout cannot be undone by a late successful hardware callback. */
    check_step(&lab, FMH_BLE_LAB_TIMEOUT, true, FMH_BLE_LAB_FAULT);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, false, FMH_BLE_LAB_FAULT);

    lab = (fmh_wch_ble_lab){0};
    check_step(&lab, FMH_BLE_LAB_ROLE_READY, true, FMH_BLE_LAB_READY);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, true, FMH_BLE_LAB_START_PENDING);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, true, FMH_BLE_LAB_ACTIVE);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, false, FMH_BLE_LAB_FAULT);

    lab = (fmh_wch_ble_lab){0};
    check_step(&lab, FMH_BLE_LAB_ROLE_READY, true, FMH_BLE_LAB_READY);
    check_step(&lab, FMH_BLE_LAB_REQUEST_START, true, FMH_BLE_LAB_START_PENDING);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STARTED, true, FMH_BLE_LAB_ACTIVE);
    check_step(&lab, FMH_BLE_LAB_REQUEST_STOP, true, FMH_BLE_LAB_STOP_PENDING);
    check_step(&lab, FMH_BLE_LAB_FAILURE, true, FMH_BLE_LAB_FAULT);
    check_step(&lab, FMH_BLE_LAB_OBSERVED_STOPPED, false, FMH_BLE_LAB_FAULT);
}

int main(void)
{
    assert(sizeof(states) / sizeof(states[0]) == 7u);
    assert(sizeof(events) / sizeof(events[0]) == 7u);

    for (size_t s = 0; s < 7u; ++s) {
        for (size_t e = 0; e < 7u; ++e) {
            fmh_wch_ble_lab lab = {states[s]};
            check_step(&lab, events[e], expected[s][e].accepted, expected[s][e].state);
        }
        fmh_wch_ble_lab lab = {states[s]};
        const fmh_wch_ble_lab_state expected_invalid =
            states[s] == FMH_BLE_LAB_STOPPED ? FMH_BLE_LAB_STOPPED : FMH_BLE_LAB_FAULT;
        check_step(&lab, (fmh_wch_ble_lab_event)137, false, expected_invalid);
        lab.state = states[s];
        check_step(&lab, (fmh_wch_ble_lab_event)-1, false, expected_invalid);
    }

    /* Corrupt/unsupported state cannot be recovered into READY by an event. */
    for (size_t e = 0; e < 7u; ++e) {
        fmh_wch_ble_lab lab = {(fmh_wch_ble_lab_state)137};
        check_step(&lab, events[e], false, FMH_BLE_LAB_FAULT);
        lab.state = (fmh_wch_ble_lab_state)-1;
        check_step(&lab, events[e], false, FMH_BLE_LAB_FAULT);
        assert(!fmh_wch_ble_lab_step(NULL, events[e]));
    }

    test_lifecycle();
    test_failure_sequences();
    puts("PASS 49 BLE lifecycle state/event pairs; invalid input, late observations and terminal failure sequences");
    return 0;
}
