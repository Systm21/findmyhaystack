/* Compile-only CH58x family SDK declaration checks for CH582 candidate review.
 * The pinned package is published for CH583. Passing does not establish
 * support for CH582 silicon, ABI, runtime behavior, linking or RF operation.
 * No SDK functions are invoked and no executable is generated. */
#include <stdint.h>
#include "CH58xBLE_LIB.h"

#define CHECK_TYPE(expression, expected) \
    _Static_assert(__builtin_types_compatible_p(__typeof__(expression), expected), \
                   "Unexpected CH58x SDK type: " #expression)

_Static_assert(sizeof(tmosTaskID) == 1, "Unexpected TMOS task ID width");
_Static_assert(sizeof(tmosEvents) == 2, "Unexpected TMOS event width");
_Static_assert(sizeof(tmosTimer) == 4, "Unexpected TMOS timer width");
_Static_assert(SYSTEM_TIME_MICROSEN == 625, "Unexpected timer tick unit");
_Static_assert(SYS_EVENT_MSG == 0x8000, "Unexpected TMOS message event");
_Static_assert(INVALID_TASK_ID == 0xFF, "Unexpected invalid task ID");
_Static_assert(B_MAX_ADV_LEN == 31, "Unexpected legacy BLE payload limit");

CHECK_TYPE((pTaskEventHandlerFn)0, tmosEvents (*)(tmosTaskID, tmosEvents));
CHECK_TYPE(&TMOS_ProcessEventRegister, tmosTaskID (*)(pTaskEventHandlerFn));
CHECK_TYPE(&TMOS_SystemProcess, void (*)(void));
CHECK_TYPE(&TMOS_GetSystemClock, uint32_t (*)(void));
CHECK_TYPE(&tmos_start_reload_task, bStatus_t (*)(tmosTaskID, tmosEvents, tmosTimer));
CHECK_TYPE(&tmos_stop_task, bStatus_t (*)(tmosTaskID, tmosEvents));
CHECK_TYPE(&tmos_clear_event, bStatus_t (*)(tmosTaskID, tmosEvents));
CHECK_TYPE(&tmos_msg_receive, uint8_t *(*)(tmosTaskID));
CHECK_TYPE(&tmos_msg_deallocate, bStatus_t (*)(uint8_t *));

/* Passive role enum and declaration parity only. WAITING is not proof of
 * completed stop. Do not mask unknown flags or infer runtime compatibility. */
_Static_assert(GAPROLE_STATE_ADV_MASK == 0xFu, "Unexpected role state layout");
_Static_assert(GAPROLE_INIT == 0 && GAPROLE_STARTED == 1 &&
               GAPROLE_ADVERTISING == 2 && GAPROLE_WAITING == 3 &&
               GAPROLE_ERROR == 6, "Unexpected role state values");
CHECK_TYPE(((gapRolesBroadcasterCBs_t *)0)->pfnStateChange,
           void (*)(gapRole_States_t));
CHECK_TYPE(&GAPRole_BroadcasterInit, bStatus_t (*)(void));
CHECK_TYPE(&GAPRole_BroadcasterStartDevice, bStatus_t (*)(gapRolesBroadcasterCBs_t *));
CHECK_TYPE(&GAPRole_SetParameter, bStatus_t (*)(uint16_t, uint16_t, void *));
CHECK_TYPE(&GAP_SetParamValue, bStatus_t (*)(uint16_t, uint16_t));
