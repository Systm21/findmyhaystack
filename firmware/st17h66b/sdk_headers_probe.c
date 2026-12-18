/* Compile-only contract probe; no executable code or hardware access. */
#include "types.h"
#include "OSAL_Timers.h"
#include "OSAL_PwrMgr.h"

_Static_assert(sizeof(uint8) == 1, "SDK uint8 width");
_Static_assert(sizeof(uint16) == 2, "SDK uint16 width");
_Static_assert(sizeof(uint32) == 4, "SDK uint32 width");
_Static_assert(sizeof(void *) == 4, "SDK requires a 32-bit target");

#define CHECK_API(symbol, type) \
    _Static_assert(_Generic(&(symbol), type: 1, default: 0), \
                   #symbol " signature differs")

CHECK_API(osal_GetSystemClock, uint32 (*)(void));
CHECK_API(osal_start_timerEx, uint8 (*)(uint8, uint16, uint32));
CHECK_API(osal_stop_timerEx, uint8 (*)(uint8, uint16));
CHECK_API(osal_get_timeoutEx, uint32 (*)(uint8, uint16));
CHECK_API(osal_pwrmgr_task_state, uint8 (*)(uint8, uint8));
CHECK_API(osal_pwrmgr_device, void (*)(uint8));

_Static_assert(PWRMGR_HOLD != PWRMGR_CONSERVE, "Task states must differ");
_Static_assert(PWRMGR_BATTERY != PWRMGR_ALWAYS_ON, "Device modes must differ");
