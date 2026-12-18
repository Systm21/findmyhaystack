#ifndef FMH_WCH_BLE_LAB_DIAGNOSTIC_H
#define FMH_WCH_BLE_LAB_DIAGNOSTIC_H
#include <stdbool.h>

/* Experimental, mutually exclusive with any other GAP application.
 * Caller must initialize the exact pinned CH592 BLE library and HAL before
 * calling begin in TMOS task context, and maintain TMOS_SystemProcess.
 * No startup/main is provided. No reset, retries, or address configuration.
 * Lab duration is a software request, not a hardware safety timer. */
typedef enum {
    FMH_WCH_DIAG_UNUSED,
    FMH_WCH_DIAG_WAIT_READY,
    FMH_WCH_DIAG_START_PENDING,
    FMH_WCH_DIAG_ACTIVE,
    FMH_WCH_DIAG_STOP_PENDING,
    FMH_WCH_DIAG_STOPPED,
    FMH_WCH_DIAG_FAULT
} fmh_wch_diag_status;

/* The exclusive lab harness must call only in response to an explicit local
 * physical owner action and provide an independent physical power cutoff.
 * The boolean is a caller contract, not hardware-attested authorization.
 * One attempt per boot; false means failure, not proof RF is off. */
bool fmh_wch_diag_begin(bool local_owner_confirmed);
/* Mandatory separate local physical stop control wired to this routine in
 * serialized task context. Never call from IRQ. No restart after cancel.
 * STOPPED is a software role observation, not verified RF shutdown. */
void fmh_wch_diag_cancel(void);
fmh_wch_diag_status fmh_wch_diag_get_status(void);

#endif
