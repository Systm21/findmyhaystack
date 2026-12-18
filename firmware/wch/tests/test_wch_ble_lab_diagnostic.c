#include "../wch_ble_lab_diagnostic.h"
#include "CH59xBLE_LIB.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Host mocks only: no SDK library, HAL, radio, device or hardware model.
 * Run each scenario in a fresh process because the real lab is one-shot. */
#define ID 3
#define START 0x0001u
#define DEADLINE 0x0002u
#define REVIEW 0x0004u
#define CONFIRM 0x0008u

static pTaskEventHandlerFn handler;
static gapRolesBroadcasterCBs_t *cb;
static tmosEvents pending;
static bool deadline_armed, reject_deadline, reject_enable, reject_disable,
            reject_confirm, reject_schedule, reject_readback, emit_idle;
static bool advertising;
static unsigned starts, enables, disables, timeouts, data_sets;

bStatus_t GAPRole_BroadcasterInit(void) { return SUCCESS; }
tmosTaskID TMOS_ProcessEventRegister(pTaskEventHandlerFn fn) {
    handler = fn;
    return ID;
}
bStatus_t GAPRole_BroadcasterStartDevice(gapRolesBroadcasterCBs_t *callbacks) {
    assert(!advertising && deadline_armed && data_sets == 1 && timeouts == 1);
    ++starts;
    cb = callbacks;
    return SUCCESS;
}
bStatus_t GAPRole_SetParameter(uint16_t param, uint16_t len, void *value) {
    const uint8_t *bytes = value;
    switch (param) {
    case GAPROLE_ADVERT_ENABLED:
        assert(len == 1);
        if (bytes[0] == TRUE) {
            assert(deadline_armed && starts == 1);
            ++enables;
            if (reject_enable) return 1;
            advertising = true;
        } else {
            assert(bytes[0] == FALSE);
            ++disables;
            if (reject_disable) return 1;
            advertising = false;
            if (emit_idle && cb) cb->pfnStateChange(GAPROLE_WAITING);
        }
        break;
    case GAPROLE_ADV_EVENT_TYPE:
        assert(len == 1 && bytes[0] == GAP_ADTYPE_ADV_NONCONN_IND);
        break;
    case GAPROLE_ADVERT_DATA: {
        static const uint8_t expected[] = {2, GAP_ADTYPE_FLAGS,
            GAP_ADTYPE_FLAGS_LIMITED | GAP_ADTYPE_FLAGS_BREDR_NOT_SUPPORTED,
            8, GAP_ADTYPE_LOCAL_NAME_COMPLETE, 'B','L','E','-','L','A','B'};
        assert(len == sizeof expected && !memcmp(bytes, expected, len));
        ++data_sets;
        break;
    }
    default:
        assert(!"Unexpected configuration");
    }
    return SUCCESS;
}
bStatus_t GAPRole_GetParameter(uint16_t param, void *value) {
    assert(param == GAPROLE_ADVERT_ENABLED);
    if (reject_readback) return 1;
    *(uint8_t *)value = advertising;
    return SUCCESS;
}
bStatus_t GAP_SetParamValue(uint16_t param, uint16_t value) {
    switch (param) {
    case TGAP_DISC_ADV_INT_MIN:
    case TGAP_DISC_ADV_INT_MAX:
        assert(value == 160); break;
    case TGAP_LIM_ADV_TIMEOUT:
        assert(value == 5); ++timeouts; break;
    default: assert(!"Unexpected GAP parameter");
    }
    return SUCCESS;
}
BOOL tmos_start_task(tmosTaskID id, tmosEvents event, tmosTimer value) {
    assert(id == ID);
    if (event == DEADLINE) {
        assert(value == 8000);
        if (reject_deadline) return FALSE;
        deadline_armed = true;
    } else {
        assert(event == CONFIRM && value == 3200);
        if (reject_confirm) return FALSE;
    }
    return TRUE;
}
bStatus_t tmos_set_event(tmosTaskID id, tmosEvents event) {
    assert(id == ID && (event == REVIEW || event == START));
    if (reject_schedule) return 1;
    pending |= event;
    return SUCCESS;
}
uint8_t *tmos_msg_receive(tmosTaskID id) { assert(id == ID); return NULL; }
bStatus_t tmos_msg_deallocate(uint8_t *msg) { (void)msg; return SUCCESS; }

static void service(tmosEvents events) {
    events |= pending; pending = 0;
    assert(handler && handler(ID, events) == 0);
}
static void observe(gapRole_States_t state) {
    assert(cb && cb->pfnStateChange && !cb->pfnScanRecv);
    cb->pfnStateChange(state);
}
static void begin(void) {
    assert(!fmh_wch_diag_begin(false));
    assert(!starts && !disables);
    assert(fmh_wch_diag_begin(true));
    assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_WAIT_READY);
    assert(!fmh_wch_diag_begin(true));
}
static void active(void) {
    begin();
    observe(GAPROLE_STARTED);
    service(0);
    assert(enables == 1 && fmh_wch_diag_get_status() == FMH_WCH_DIAG_START_PENDING);
    observe(GAPROLE_ADVERTISING);
    assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_ACTIVE);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    const char *test = argv[1];
    if (!strcmp(test, "success") || !strcmp(test, "cancel")) {
        active();
        emit_idle = true;
        if (!strcmp(test, "cancel")) fmh_wch_diag_cancel();
        else service(DEADLINE);
        assert(!advertising && disables == 2 && enables == 1);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_STOPPED);
        service(CONFIRM);
        assert(!fmh_wch_diag_begin(true));
    } else if (!strcmp(test, "no-deadline")) {
        reject_deadline = true;
        assert(!fmh_wch_diag_begin(true));
        assert(!starts && !enables && !advertising);
    } else if (!strcmp(test, "deadline-before-ready")) {
        begin();
        observe(GAPROLE_STARTED);
        service(DEADLINE);
        assert(!enables && !advertising && disables == 2);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "cancel-before-ready")) {
        begin();
        fmh_wch_diag_cancel();
        observe(GAPROLE_STARTED);
        service(0);
        assert(!enables && !advertising && disables == 2);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "cancel-before-begin")) {
        fmh_wch_diag_cancel();
        assert(!fmh_wch_diag_begin(true));
        assert(!starts && !disables);
    } else if (!strcmp(test, "enable-rejected")) {
        begin();
        reject_enable = true;
        observe(GAPROLE_STARTED);
        service(0);
        assert(disables == 2 && enables == 1 && !advertising);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "disable-rejected")) {
        active();
        reject_disable = true;
        service(DEADLINE);
        assert(advertising && fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
        fmh_wch_diag_cancel();
        assert(disables == 3 && advertising);
        fmh_wch_diag_cancel();
        assert(disables == 3);
    } else if (!strcmp(test, "confirm-timeout")) {
        active();
        service(DEADLINE);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_STOP_PENDING);
        service(CONFIRM);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "confirm-timer-rejected")) {
        active();
        reject_confirm = true;
        service(DEADLINE);
        assert(disables == 2 && !advertising);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "late-active")) {
        active();
        emit_idle = true;
        service(DEADLINE);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_STOPPED);
        observe(GAPROLE_ADVERTISING);
        service(0);
        assert(disables == 3 && !advertising);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "readback-rejected")) {
        active();
        emit_idle = true;
        reject_readback = true;
        service(DEADLINE);
        assert(!advertising && fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "schedule-rejected")) {
        begin();
        reject_schedule = true;
        observe(GAPROLE_STARTED);
        service(DEADLINE);
        assert(!enables && !advertising);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else if (!strcmp(test, "auto-expired")) {
        active();
        observe(GAPROLE_WAITING);
        service(0);
        assert(disables == 2 && !advertising);
        assert(fmh_wch_diag_get_status() == FMH_WCH_DIAG_FAULT);
    } else {
        assert(!"Unknown test");
    }
    puts(test);
    return 0;
}
