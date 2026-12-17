#include "CH59xBLE_LIB.h"
#include "../wch_ble_role_observation.h"
#include <assert.h>
#include <stdio.h>
#include <stdint.h>

int main(void)
{
    assert(fmh_wch_ble_observe_role(GAPROLE_INIT) == FMH_BLE_ROLE_UNINITIALIZED);
    assert(fmh_wch_ble_observe_role(GAPROLE_STARTED) == FMH_BLE_ROLE_STARTED_IDLE);
    assert(fmh_wch_ble_observe_role(GAPROLE_ADVERTISING) == FMH_BLE_ROLE_ADVERTISING);
    assert(fmh_wch_ble_observe_role(GAPROLE_WAITING) == FMH_BLE_ROLE_WAITING);
    assert(fmh_wch_ble_observe_role(GAPROLE_ERROR) == FMH_BLE_ROLE_UNEXPECTED);
    for (uint32_t state = 4; state < 4096; ++state)
        assert(fmh_wch_ble_observe_role(state) == FMH_BLE_ROLE_UNEXPECTED);
    assert(fmh_wch_ble_observe_role(UINT32_MAX) == FMH_BLE_ROLE_UNEXPECTED);
    puts("PASS pinned SDK role observations including ambiguous waiting state and unexpected flags");
}
