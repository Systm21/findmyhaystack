#include "wch_ble_lab_state.h"

bool fmh_wch_ble_lab_step(fmh_wch_ble_lab *lab, fmh_wch_ble_lab_event event)
{
    if (!lab) return false;
    switch (lab->state) {
        case FMH_BLE_LAB_WAIT_READY:
        case FMH_BLE_LAB_READY:
        case FMH_BLE_LAB_START_PENDING:
        case FMH_BLE_LAB_ACTIVE:
        case FMH_BLE_LAB_STOP_PENDING:
            break;
        case FMH_BLE_LAB_STOPPED:
            if (event == FMH_BLE_LAB_OBSERVED_STARTED ||
                event == FMH_BLE_LAB_FAILURE) {
                lab->state = FMH_BLE_LAB_FAULT;
                return event == FMH_BLE_LAB_FAILURE;
            }
            return false;
        case FMH_BLE_LAB_FAULT:
            return false;
        default:
            lab->state = FMH_BLE_LAB_FAULT;
            return false;
    }

    switch (event) {
        case FMH_BLE_LAB_REQUEST_START:
            if (lab->state != FMH_BLE_LAB_READY) return false;
            lab->state = FMH_BLE_LAB_START_PENDING;
            return true;
        case FMH_BLE_LAB_REQUEST_STOP:
            if (lab->state != FMH_BLE_LAB_ACTIVE) return false;
            lab->state = FMH_BLE_LAB_STOP_PENDING;
            return true;
        case FMH_BLE_LAB_ROLE_READY:
            if (lab->state == FMH_BLE_LAB_WAIT_READY) {
                lab->state = FMH_BLE_LAB_READY;
                return true;
            }
            break;
        case FMH_BLE_LAB_OBSERVED_STARTED:
            if (lab->state == FMH_BLE_LAB_START_PENDING) {
                lab->state = FMH_BLE_LAB_ACTIVE;
                return true;
            }
            break;
        case FMH_BLE_LAB_OBSERVED_STOPPED:
            if (lab->state == FMH_BLE_LAB_STOP_PENDING) {
                lab->state = FMH_BLE_LAB_STOPPED;
                return true;
            }
            break;
        case FMH_BLE_LAB_FAILURE:
        case FMH_BLE_LAB_TIMEOUT:
            lab->state = FMH_BLE_LAB_FAULT;
            return true;
        default:
            break;
    }
    lab->state = FMH_BLE_LAB_FAULT;
    return false;
}
