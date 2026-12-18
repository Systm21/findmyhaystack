#include "adc_session.h"
#include <stddef.h>

static void complete(fmh_adc_session *s, fmh_adc_state state, uint16_t value)
{
    bool stopped = s->ops->stop(s->context);
    fmh_tick_invalidate(&s->deadline);
    if (!fmh_power_release(s->guard, FMH_POWER_ADC, stopped)) {
        s->state = FMH_ADC_FAULT;
        s->value = 0;
    } else {
        s->guard = NULL;
        s->state = state;
        s->value = state == FMH_ADC_READY ? value : 0;
    }
    s->ops = NULL;
    s->context = NULL;
}

bool fmh_adc_begin(fmh_adc_session *s, fmh_power_lease *guard,
                   const fmh_adc_ops *ops, void *context,
                   uint32_t now, uint32_t timeout_ticks)
{
    if (!s || s->state == FMH_ADC_BUSY || s->state == FMH_ADC_READY || s->state == FMH_ADC_FAULT ||
        !guard || !ops || !ops->start || !ops->poll || !ops->stop)
        return false;
    fmh_tick_deadline timer;
    if (!fmh_tick_arm(&timer, now, timeout_ticks) ||
        !fmh_power_acquire(guard, FMH_POWER_ADC))
        return false;
    s->deadline = timer;
    s->guard = guard;
    s->ops = ops;
    s->context = context;
    s->state = FMH_ADC_BUSY;
    s->value = 0;
    if (!ops->start(context)) {
        /* Start may have partially enabled hardware. Always clean up. */
        complete(s, FMH_ADC_FAILED, 0);
        return false;
    }
    return true;
}

fmh_adc_state fmh_adc_step(fmh_adc_session *s, uint32_t now)
{
    if (!s) return FMH_ADC_FAULT;
    if (s->state != FMH_ADC_BUSY) return s->state;
    if (fmh_tick_poll(&s->deadline, now) != FMH_TICK_WAITING) {
        complete(s, FMH_ADC_FAILED, 0);
        return s->state;
    }
    uint16_t value = 0;
    fmh_adc_observation observation = s->ops->poll(s->context, &value);
    if (observation != FMH_ADC_PENDING)
        complete(s, observation == FMH_ADC_COMPLETE ? FMH_ADC_READY : FMH_ADC_FAILED, value);
    return s->state;
}

fmh_adc_state fmh_adc_cancel(fmh_adc_session *s)
{
    if (!s) return FMH_ADC_FAULT;
    if (s->state == FMH_ADC_BUSY) complete(s, FMH_ADC_CANCELLED, 0);
    return s->state;
}

bool fmh_adc_take(fmh_adc_session *s, uint16_t *value)
{
    if (!s || !value || s->state != FMH_ADC_READY) return false;
    *value = s->value;
    s->value = 0;
    s->state = FMH_ADC_IDLE;
    return true;
}

bool fmh_adc_recover(fmh_adc_session *s, bool confirmed_off)
{
    if (!s || s->state != FMH_ADC_FAULT || !confirmed_off || !s->guard)
        return false;
    /* Recovery belongs to the same guard that owned the failed conversion. */
    if (!fmh_power_recover(s->guard, FMH_POWER_ADC, true))
        return false;
    s->guard = NULL;
    s->state = FMH_ADC_IDLE;
    return true;
}
