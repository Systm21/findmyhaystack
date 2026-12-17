#ifndef FMH_WCH_BLE_ROLE_OBSERVATION_H
#define FMH_WCH_BLE_ROLE_OBSERVATION_H
#include <stdint.h>

typedef enum {
    FMH_BLE_ROLE_UNINITIALIZED,
    FMH_BLE_ROLE_STARTED_IDLE,
    FMH_BLE_ROLE_ADVERTISING,
    FMH_BLE_ROLE_WAITING,
    FMH_BLE_ROLE_UNEXPECTED
} fmh_wch_ble_role_observation;

/* Passive interpretation of a pinned SDK state value for lab diagnostics.
 * It does not emit a state-machine event automatically or prove over-air
 * activity, readiness, stop completion, or SDK operation success. */
fmh_wch_ble_role_observation fmh_wch_ble_observe_role(uint32_t state);
#endif
