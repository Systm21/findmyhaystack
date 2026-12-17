#include "CH59xBLE_LIB.h"
#include "wch_ble_role_observation.h"

_Static_assert(GAPROLE_STATE_ADV_MASK == 0xFu, "Role state layout changed");
_Static_assert(GAPROLE_INIT == 0 && GAPROLE_STARTED == 1 &&
               GAPROLE_ADVERTISING == 2 && GAPROLE_WAITING == 3 &&
               GAPROLE_ERROR == 6, "Unexpected vendor role states");

/* Exact state matching intentionally rejects optional and unknown upper
 * flag bits; this lab observation does not qualify extended modes. */
fmh_wch_ble_role_observation fmh_wch_ble_observe_role(uint32_t state)
{
    switch (state) {
        case GAPROLE_INIT: return FMH_BLE_ROLE_UNINITIALIZED;
        case GAPROLE_STARTED: return FMH_BLE_ROLE_STARTED_IDLE;
        case GAPROLE_ADVERTISING: return FMH_BLE_ROLE_ADVERTISING;
        case GAPROLE_WAITING: return FMH_BLE_ROLE_WAITING;
        default: return FMH_BLE_ROLE_UNEXPECTED;
    }
}
