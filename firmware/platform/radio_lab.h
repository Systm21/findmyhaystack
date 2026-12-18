#ifndef FMH_PLATFORM_RADIO_LAB_H
#define FMH_PLATFORM_RADIO_LAB_H

#include <stdbool.h>
#include <stdint.h>

/* One-shot, local non-location diagnostics only. This module has no radio,
 * payload, address, key, networking or SDK dependency. Calls must be serialized
 * in task context; the adapter owns all asynchronous I/O and deadline polling.
 * These are safety bounds for a lab session, not a radio advertising cadence. */
#define FMH_RADIO_LAB_TRANSITION_LIMIT_MS UINT64_C(1000)
#define FMH_RADIO_LAB_SESSION_LIMIT_MS UINT64_C(5000)

typedef enum {
    FMH_RADIO_LAB_BOOT_STOP_PENDING = 0,
    FMH_RADIO_LAB_READY_OFF,
    FMH_RADIO_LAB_START_PENDING,
    FMH_RADIO_LAB_ACTIVE,
    FMH_RADIO_LAB_STOP_PENDING,
    FMH_RADIO_LAB_STOPPED,
    FMH_RADIO_LAB_FAULT_UNKNOWN,
    FMH_RADIO_LAB_FAULT_OFF
} fmh_radio_lab_state;

typedef enum {
    FMH_RADIO_LAB_POLL = 0,
    FMH_RADIO_LAB_OWNER_START,
    FMH_RADIO_LAB_OWNER_SHUTDOWN,
    FMH_RADIO_LAB_START_CONFIRMED,
    FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED,
    FMH_RADIO_LAB_SDK_FAILURE,
    FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED
} fmh_radio_lab_event;

typedef enum {
    FMH_RADIO_LAB_NO_ACTION = 0,
    FMH_RADIO_LAB_START_NEUTRAL,
    FMH_RADIO_LAB_STOP_AND_FENCE,
    FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN
} fmh_radio_lab_action_kind;

typedef struct {
    fmh_radio_lab_action_kind kind;
    uint32_t token;
} fmh_radio_lab_action;

typedef struct {
    fmh_radio_lab_state state;
    uint64_t last_ms;
    uint64_t phase_ms;
    uint64_t session_ms;
    uint32_t token;
    bool fault;
    bool owner_shutdown;
    bool initialized;
} fmh_radio_lab;

/* Zero-initialize the object before use. Initialize once per independently
 * secured session (not a way to clear a
 * fault while a radio may be active). Return a STOP_AND_FENCE action that the
 * adapter must execute before a physical owner-start action is accepted. */
fmh_radio_lab_action fmh_radio_lab_init(fmh_radio_lab *lab, uint64_t now_ms);

/* Supply a non-wrapping monotonic timestamp; poll with an independent timer and
 * bound dispatch latency. Owner actions must originate from local physical owner
 * controls. No action means no new command; it does not mean RF is disabled.
 *
 * For SDK confirmations supply the original command's token. START_CONFIRMED
 * means verified started, not accepted/submitted. STOP_BARRIER_CONFIRMED means
 * verified inactive AND that every earlier start request is fenced/cancelled, so
 * none can take effect after the barrier. A rejected SDK command is SDK_FAILURE,
 * never a success. If an SDK cannot prove the barrier, do not report success.
 *
 * On REQUEST_PHYSICAL_SHUTDOWN the adapter must immediately engage independent
 * physical shutdown and signal the fault locally; software cannot assert radio
 * off. PHYSICAL_OFF_CONFIRMED is reserved for independently verified isolation
 * and disabled pending work (token ignored); it never re-arms a session. */
fmh_radio_lab_action fmh_radio_lab_step(fmh_radio_lab *lab,
                                       fmh_radio_lab_event event,
                                       uint32_t token, uint64_t now_ms);

/* True only after a verified stop barrier or independently confirmed isolation.
 * The result is a software record of adapter evidence, not a physical sensor. */
bool fmh_radio_lab_off_confirmed(const fmh_radio_lab *lab);

#endif
