#ifndef FMH_WCH_BLE_LAB_STATE_H
#define FMH_WCH_BLE_LAB_STATE_H
#include <stdbool.h>

/* One-shot state machine for non-location BLE lab diagnostics. Nothing in
 * this interface drives a radio, configures identities or advertises data.
 * Zero-init once before a lab session. Only use in serialized task context. */
typedef enum {
    FMH_BLE_LAB_WAIT_READY,
    FMH_BLE_LAB_READY,
    FMH_BLE_LAB_START_PENDING,
    FMH_BLE_LAB_ACTIVE,
    FMH_BLE_LAB_STOP_PENDING,
    FMH_BLE_LAB_STOPPED,
    FMH_BLE_LAB_FAULT
} fmh_wch_ble_lab_state;

typedef enum {
    FMH_BLE_LAB_ROLE_READY,
    FMH_BLE_LAB_REQUEST_START,
    FMH_BLE_LAB_OBSERVED_STARTED,
    FMH_BLE_LAB_REQUEST_STOP,
    FMH_BLE_LAB_OBSERVED_STOPPED,
    FMH_BLE_LAB_FAILURE,
    FMH_BLE_LAB_TIMEOUT
} fmh_wch_ble_lab_event;

typedef struct {
    fmh_wch_ble_lab_state state;
} fmh_wch_ble_lab;

/* true: event accepted. Requests alone do not prove radio status. Observed
 * events must mean verified completion, not a successful command submission.
 * Caller must provide a bounded independent timeout for each pending state
 * (including WAIT_READY) and report rejected SDK commands as FAILURE.
 * FAULT means radio state unknown, not necessarily stopped; require
 * independently verified lab shutdown/reset before a new session.
 * STOPPED is terminal except late active/error evidence invalidates it. */
bool fmh_wch_ble_lab_step(fmh_wch_ble_lab *lab, fmh_wch_ble_lab_event event);

#endif
