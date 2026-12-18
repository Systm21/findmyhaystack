#include "wch_ble_lab_diagnostic.h"
#include "CH59xBLE_LIB.h"

#if !defined(FMH_CH592_NEUTRAL_BLE_LAB) || FMH_CH592_NEUTRAL_BLE_LAB != 1
#error "Explicit opt-in required; compile only for isolated CH592 lab qualification"
#endif

/* Dedicated pinned-SDK TMOS task. Fixed one-shot software deadline including
 * role startup. A second timeout only checks whether shutdown was reported. */
#define LAB_EVT_START 0x0001u
#define LAB_EVT_DEADLINE 0x0002u
#define LAB_EVT_REVIEW 0x0004u
#define LAB_EVT_CONFIRM 0x0008u
#define LAB_SECS 5u
#define LAB_CONFIRM_SECS 2u
#define LAB_ADV_INTERVAL 160u
#define LAB_TICKS_PER_SEC 1600u

#if SYSTEM_TIME_MICROSEN != 625
#error "Unexpected TMOS clock unit"
#endif

static fmh_wch_diag_status status;
static tmosTaskID task = INVALID_TASK_ID;
static bool role_initialized;
static bool role_ready;
static bool observed_idle;
static bool stop_requested;
static bool disable_submitted;
static unsigned disable_attempts;

/* Non-connectable, never contains identifiers, manufacturer/service data,
 * location-network formats or configurable payload bytes. GAP API is not
 * const-qualified; static buffers avoid ownership/lifetime assumptions. */
static uint8_t payload[] = {
    2, GAP_ADTYPE_FLAGS, GAP_ADTYPE_FLAGS_LIMITED | GAP_ADTYPE_FLAGS_BREDR_NOT_SUPPORTED,
    8, GAP_ADTYPE_LOCAL_NAME_COMPLETE, 'B','L','E','-','L','A','B'
};
static uint8_t disabled = FALSE;
static uint8_t enabled = TRUE;
static uint8_t adv_type = GAP_ADTYPE_ADV_NONCONN_IND;

static bool set_enabled(uint8_t *value)
{
    return GAPRole_SetParameter(GAPROLE_ADVERT_ENABLED, 1, value) == SUCCESS;
}

static void mark_fault(void)
{
    status = FMH_WCH_DIAG_FAULT;
    stop_requested = true;
}

/* Callback never submits a GAP command recursively. Any late active
 * observation following shutdown will trigger a further disable attempt. */
static void notify(gapRole_States_t state)
{
    switch (state) {
    case GAPROLE_STARTED:
        if (status == FMH_WCH_DIAG_WAIT_READY && !role_ready) {
            role_ready = true;
            if (tmos_set_event(task, LAB_EVT_START) != SUCCESS)
                mark_fault();
        } else if (status == FMH_WCH_DIAG_STOP_PENDING ||
                   status == FMH_WCH_DIAG_FAULT) {
            observed_idle = true;
        } else {
            mark_fault();
        }
        break;
    case GAPROLE_ADVERTISING:
        observed_idle = false;
        if (status == FMH_WCH_DIAG_START_PENDING) {
            status = FMH_WCH_DIAG_ACTIVE;
        } else {
            mark_fault();
            disable_submitted = false;
        }
        break;
    case GAPROLE_WAITING:
        observed_idle = true;
        if (status != FMH_WCH_DIAG_STOP_PENDING && status != FMH_WCH_DIAG_FAULT &&
            status != FMH_WCH_DIAG_STOPPED) {
            /* Unsolicited auto-expiration is not a successful lab stop, but
             * still explicitly disable to prevent later automatic restart. */
            mark_fault();
        }
        break;
    default:
        mark_fault();
        disable_submitted = false;
        break;
    }
    if (stop_requested && tmos_set_event(task, LAB_EVT_REVIEW) != SUCCESS)
        mark_fault();
}

static gapRolesBroadcasterCBs_t callbacks = {notify, NULL};

static void review_stop(void)
{
    if (!stop_requested || !role_initialized)
        return;

    if (!disable_submitted) {
        if (disable_attempts >= 2u) {
            mark_fault();
            return;
        }
        ++disable_attempts;
        /* Set before call in case the GAP callback fires synchronously. */
        disable_submitted = true;
        if (!set_enabled(&disabled)) {
            mark_fault();
            /* Do not loop or re-enable. Deadline/late callbacks may call
             * this routine again once, but physical shutdown is unproven. */
            disable_submitted = false;
            return;
        }
    }

    if (status == FMH_WCH_DIAG_STOP_PENDING && observed_idle && disable_submitted) {
        uint8_t value = TRUE;
        if (GAPRole_GetParameter(GAPROLE_ADVERT_ENABLED, &value) != SUCCESS || value != FALSE)
            mark_fault();
        else
            status = FMH_WCH_DIAG_STOPPED;
    }
}

static void request_stop(void)
{
    if (status == FMH_WCH_DIAG_ACTIVE) {
        status = FMH_WCH_DIAG_STOP_PENDING;
        stop_requested = true;
        observed_idle = false;
        /* Failure still submits disable immediately. */
        if (!tmos_start_task(task, LAB_EVT_CONFIRM, LAB_CONFIRM_SECS * LAB_TICKS_PER_SEC))
            mark_fault();
    } else if (status != FMH_WCH_DIAG_STOPPED &&
               status != FMH_WCH_DIAG_STOP_PENDING) {
        mark_fault();
    }
    review_stop();
}

static tmosEvents process(tmosTaskID id, tmosEvents events)
{
    if (id != task) {
        mark_fault();
        return 0;
    }
    /* Stop beats any ready/start event from the same scheduler batch. */
    if (events & LAB_EVT_DEADLINE) {
        request_stop();
        events &= (tmosEvents)~LAB_EVT_DEADLINE;
    }
    if (events & LAB_EVT_CONFIRM) {
        review_stop();
        if (status != FMH_WCH_DIAG_STOPPED)
            mark_fault();
        events &= (tmosEvents)~LAB_EVT_CONFIRM;
    }
    if (events & LAB_EVT_REVIEW) {
        review_stop();
        events &= (tmosEvents)~LAB_EVT_REVIEW;
    }
    if (events & LAB_EVT_START) {
        if (status == FMH_WCH_DIAG_WAIT_READY && role_ready && !stop_requested) {
            status = FMH_WCH_DIAG_START_PENDING;
            if (!set_enabled(&enabled)) {
                mark_fault();
                review_stop();
            }
        }
        events &= (tmosEvents)~LAB_EVT_START;
    }
    if (events & SYS_EVENT_MSG) {
        /* No message content is used or retained. */
        uint8_t *msg = tmos_msg_receive(task);
        if (msg)
            (void)tmos_msg_deallocate(msg);
        events &= (tmosEvents)~SYS_EVENT_MSG;
    }
    if (events) {
        mark_fault();
        review_stop();
    }
    return 0;
}

bool fmh_wch_diag_begin(bool local_owner_confirmed)
{
    if (!local_owner_confirmed || status != FMH_WCH_DIAG_UNUSED)
        return false;
    status = FMH_WCH_DIAG_WAIT_READY;

    if (GAPRole_BroadcasterInit() != SUCCESS) {
        mark_fault();
        return false;
    }
    role_initialized = true;
    /* Role defaults advertising enabled. Disable before starting the role. */
    if (!set_enabled(&disabled)) {
        mark_fault();
        return false;
    }
    task = TMOS_ProcessEventRegister(process);
    if (task == INVALID_TASK_ID ||
        GAPRole_SetParameter(GAPROLE_ADV_EVENT_TYPE, 1, &adv_type) != SUCCESS ||
        GAPRole_SetParameter(GAPROLE_ADVERT_DATA, sizeof(payload), payload) != SUCCESS ||
        GAP_SetParamValue(TGAP_DISC_ADV_INT_MIN, LAB_ADV_INTERVAL) != SUCCESS ||
        GAP_SetParamValue(TGAP_DISC_ADV_INT_MAX, LAB_ADV_INTERVAL) != SUCCESS ||
        GAP_SetParamValue(TGAP_LIM_ADV_TIMEOUT, LAB_SECS) != SUCCESS ||
        !tmos_start_task(task, LAB_EVT_DEADLINE, LAB_SECS * LAB_TICKS_PER_SEC)) {
        mark_fault();
        review_stop();
        return false;
    }
    /* No advertisement enable before successful initialization and timer. */
    if (GAPRole_BroadcasterStartDevice(&callbacks) != SUCCESS) {
        mark_fault();
        review_stop();
        return false;
    }
    return status != FMH_WCH_DIAG_FAULT;
}

void fmh_wch_diag_cancel(void)
{
    /* Physical stop is serviced in serialized task context by the caller.
     * Cancellation before start prevents later startup during this boot. */
    if (status == FMH_WCH_DIAG_UNUSED) {
        mark_fault();
        return;
    }
    request_stop();
}

fmh_wch_diag_status fmh_wch_diag_get_status(void)
{
    return status;
}
