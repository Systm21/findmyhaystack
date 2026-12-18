#include "radio_lab.h"

static fmh_radio_lab_action action(fmh_radio_lab_action_kind kind, uint32_t token)
{
    fmh_radio_lab_action out = {kind, token};
    return out;
}

static fmh_radio_lab_action none(void)
{
    return action(FMH_RADIO_LAB_NO_ACTION, 0);
}

static fmh_radio_lab_action physical_shutdown(fmh_radio_lab *lab)
{
    lab->fault = true;
    lab->owner_shutdown = true;
    lab->state = FMH_RADIO_LAB_FAULT_UNKNOWN;
    return action(FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
}

static fmh_radio_lab_action begin_stop(fmh_radio_lab *lab, uint64_t now_ms,
                                       bool fault)
{
    lab->fault = lab->fault || fault;
    lab->owner_shutdown = true;
    lab->phase_ms = now_ms;
    lab->state = FMH_RADIO_LAB_STOP_PENDING;
    if (lab->token == UINT32_MAX) return physical_shutdown(lab);
    return action(FMH_RADIO_LAB_STOP_AND_FENCE, ++lab->token);
}

fmh_radio_lab_action fmh_radio_lab_init(fmh_radio_lab *lab, uint64_t now_ms)
{
    if (!lab) return action(FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
    lab->state = FMH_RADIO_LAB_BOOT_STOP_PENDING;
    lab->last_ms = lab->phase_ms = lab->session_ms = now_ms;
    lab->token = 1;
    lab->fault = false;
    lab->owner_shutdown = false;
    lab->initialized = true;
    return action(FMH_RADIO_LAB_STOP_AND_FENCE, lab->token);
}

bool fmh_radio_lab_off_confirmed(const fmh_radio_lab *lab)
{
    return lab && lab->initialized &&
        (lab->state == FMH_RADIO_LAB_READY_OFF ||
         lab->state == FMH_RADIO_LAB_STOPPED ||
         lab->state == FMH_RADIO_LAB_FAULT_OFF);
}

fmh_radio_lab_action fmh_radio_lab_step(fmh_radio_lab *lab,
                                       fmh_radio_lab_event event,
                                       uint32_t token, uint64_t now_ms)
{
    if (!lab || !lab->initialized)
        return action(FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);

    /* Independent isolation is terminal, including if the clock has failed. */
    if (event == FMH_RADIO_LAB_PHYSICAL_OFF_CONFIRMED) {
        lab->owner_shutdown = true;
        lab->state = lab->fault ? FMH_RADIO_LAB_FAULT_OFF : FMH_RADIO_LAB_STOPPED;
        return none();
    }
    if (now_ms < lab->last_ms) return physical_shutdown(lab);
    lab->last_ms = now_ms;

    /* Timeouts win over queued acknowledgements at the deadline. After a stop
     * timeout do not trust late SDK callbacks; demand independent isolation. */
    switch (lab->state) {
    case FMH_RADIO_LAB_BOOT_STOP_PENDING:
    case FMH_RADIO_LAB_STOP_PENDING:
        if (now_ms - lab->phase_ms >= FMH_RADIO_LAB_TRANSITION_LIMIT_MS)
            return physical_shutdown(lab);
        break;
    case FMH_RADIO_LAB_START_PENDING:
        if (now_ms - lab->phase_ms >= FMH_RADIO_LAB_TRANSITION_LIMIT_MS)
            return begin_stop(lab, now_ms, true);
        break;
    case FMH_RADIO_LAB_ACTIVE:
        if (now_ms - lab->session_ms >= FMH_RADIO_LAB_SESSION_LIMIT_MS)
            return begin_stop(lab, now_ms, event == FMH_RADIO_LAB_SDK_FAILURE ||
                              event == FMH_RADIO_LAB_START_CONFIRMED);
        break;
    case FMH_RADIO_LAB_READY_OFF:
    case FMH_RADIO_LAB_STOPPED:
    case FMH_RADIO_LAB_FAULT_OFF:
    case FMH_RADIO_LAB_FAULT_UNKNOWN:
        break;
    default:
        return physical_shutdown(lab);
    }

    switch (event) {
    case FMH_RADIO_LAB_POLL:
        return none();
    case FMH_RADIO_LAB_OWNER_START:
        if (lab->state != FMH_RADIO_LAB_READY_OFF || lab->owner_shutdown || lab->fault)
            return none();
        if (lab->token == UINT32_MAX) return physical_shutdown(lab);
        lab->session_ms = lab->phase_ms = now_ms;
        lab->state = FMH_RADIO_LAB_START_PENDING;
        return action(FMH_RADIO_LAB_START_NEUTRAL, ++lab->token);
    case FMH_RADIO_LAB_OWNER_SHUTDOWN:
        lab->owner_shutdown = true;
        if (lab->state == FMH_RADIO_LAB_READY_OFF) {
            lab->state = FMH_RADIO_LAB_STOPPED;
        } else if (lab->state == FMH_RADIO_LAB_START_PENDING ||
                   lab->state == FMH_RADIO_LAB_ACTIVE) {
            return begin_stop(lab, now_ms, false);
        } else if (lab->state == FMH_RADIO_LAB_FAULT_UNKNOWN) {
            return action(FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
        }
        return none();
    case FMH_RADIO_LAB_START_CONFIRMED:
        if (lab->state == FMH_RADIO_LAB_START_PENDING && token == lab->token) {
            lab->state = FMH_RADIO_LAB_ACTIVE;
            return none();
        }
        /* An old start can finish before its stop fence, but not after one.
         * Never accept a stale or wrong-token event as an active transition. */
        if (lab->state == FMH_RADIO_LAB_STOP_PENDING && token == lab->token - 1U)
            return none();
        if (lab->state == FMH_RADIO_LAB_FAULT_UNKNOWN)
            return action(FMH_RADIO_LAB_REQUEST_PHYSICAL_SHUTDOWN, 0);
        if (lab->state == FMH_RADIO_LAB_STOP_PENDING ||
            lab->state == FMH_RADIO_LAB_BOOT_STOP_PENDING)
            return physical_shutdown(lab);
        return begin_stop(lab, now_ms, true);
    case FMH_RADIO_LAB_STOP_BARRIER_CONFIRMED:
        if (token != lab->token) return none();
        if (lab->state == FMH_RADIO_LAB_BOOT_STOP_PENDING) {
            lab->state = lab->owner_shutdown ? FMH_RADIO_LAB_STOPPED : FMH_RADIO_LAB_READY_OFF;
        } else if (lab->state == FMH_RADIO_LAB_STOP_PENDING) {
            lab->state = lab->fault ? FMH_RADIO_LAB_FAULT_OFF : FMH_RADIO_LAB_STOPPED;
        }
        return none();
    case FMH_RADIO_LAB_SDK_FAILURE:
        /* Failure is conservative even if stale or unattributed. */
        if (lab->state == FMH_RADIO_LAB_BOOT_STOP_PENDING ||
            lab->state == FMH_RADIO_LAB_STOP_PENDING ||
            lab->state == FMH_RADIO_LAB_FAULT_UNKNOWN)
            return physical_shutdown(lab);
        return begin_stop(lab, now_ms, true);
    default:
        return physical_shutdown(lab);
    }
}
