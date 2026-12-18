#include "ch592_integrated_owner.h"

/* Stable release followed by stable press; no held-at-boot activation.
 * Ten samples at nominal 10 ms intervals is not a hardware safety timer. */
#define STABLE_SAMPLES 10u

fmh_owner_action fmh_owner_sample(fmh_owner_gate *gate, bool start, bool stop)
{
    if (!gate) return FMH_OWNER_CANCEL;
    if (gate->state == FMH_OWNER_LOCKED) return FMH_OWNER_NO_ACTION;
    if (stop) {
        gate->state = FMH_OWNER_LOCKED;
        gate->count = 0;
        return FMH_OWNER_CANCEL;
    }
    switch (gate->state) {
    case FMH_OWNER_WAIT_RELEASE:
        if (start) gate->count = 0;
        else if (++gate->count >= STABLE_SAMPLES) {
            gate->state = FMH_OWNER_WAIT_PRESS;
            gate->count = 0;
        }
        break;
    case FMH_OWNER_WAIT_PRESS:
        if (!start) gate->count = 0;
        else if (++gate->count >= STABLE_SAMPLES) {
            gate->state = FMH_OWNER_STARTED;
            gate->count = 0;
            return FMH_OWNER_START;
        }
        break;
    case FMH_OWNER_STARTED:
        break;
    default:
        gate->state = FMH_OWNER_LOCKED;
        return FMH_OWNER_CANCEL;
    }
    return FMH_OWNER_NO_ACTION;
}
