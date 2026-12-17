/* Compile-only SDK contract check; no executable, radio activity or SDK code
 * is distributed by this project. Includes the external vendor SDK header. */
#include <stdint.h>
#include "CH59xBLE_LIB.h"

#define CHECK_TYPE(expression, expected) \
    _Static_assert(__builtin_types_compatible_p(__typeof__(expression), expected), \
                   "Unexpected SDK type: " #expression)

_Static_assert(sizeof(tmosTaskID) == 1, "Unexpected TMOS task ID width");
_Static_assert(sizeof(tmosEvents) == 2, "Unexpected TMOS event width");
_Static_assert(sizeof(tmosTimer) == 4, "Unexpected TMOS timer width");
_Static_assert(B_MAX_ADV_LEN == 31, "Unexpected legacy BLE payload limit");

/* Check the application scheduler and task registration declarations. */
CHECK_TYPE(&TMOS_ProcessEventRegister, tmosTaskID (*)(pTaskEventHandlerFn));
CHECK_TYPE(&TMOS_SystemProcess, void (*)(void));
CHECK_TYPE(&TMOS_GetSystemClock, uint32_t (*)(void));
CHECK_TYPE(&tmos_start_reload_task, bStatus_t (*)(tmosTaskID, tmosEvents, tmosTimer));
CHECK_TYPE(&tmos_stop_task, bStatus_t (*)(tmosTaskID, tmosEvents));
CHECK_TYPE((pTaskEventHandlerFn)0, tmosEvents (*)(tmosTaskID, tmosEvents));

/* The functions are not called here. Runtime semantics, callbacks and public
 * address support remain unverified and require separate hardware tests. */
CHECK_TYPE(&GAPRole_BroadcasterStartDevice, bStatus_t (*)(gapRolesBroadcasterCBs_t *));
CHECK_TYPE(&GAPRole_SetParameter, bStatus_t (*)(uint16_t, uint16_t, void *));
CHECK_TYPE(&GAP_SetParamValue, bStatus_t (*)(uint16_t, uint16_t));
CHECK_TYPE(&GAP_ConfigDeviceAddr, bStatus_t (*)(uint8_t, uint8_t *));
CHECK_TYPE(((gapRolesBroadcasterCBs_t *)0)->pfnStateChange,
           void (*)(gapRole_States_t));
