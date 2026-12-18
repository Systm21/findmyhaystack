#include "../adc_session.h"
#include <assert.h>
#include <stdio.h>

typedef struct {
    bool start_ok, stop_ok;
    fmh_adc_observation result;
    unsigned starts, polls, stops;
} mock;
static bool start(void *p) { mock *m = p; m->starts++; return m->start_ok; }
static fmh_adc_observation poll(void *p, uint16_t *out) {
    mock *m = p; m->polls++; *out = 2314; return m->result;
}
static bool stop(void *p) { mock *m = p; m->stops++; return m->stop_ok; }
static const fmh_adc_ops ops = {start, poll, stop};

int main(void)
{
    fmh_adc_session a = {0};
    fmh_power_lease g;
    fmh_power_init(&g, 0);
    mock m = {true, true, FMH_ADC_PENDING, 0, 0, 0};
    uint16_t out = 88;
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 0, 0));
    assert(!m.starts);
    assert(fmh_power_acquire(&g, FMH_POWER_ADC));
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 0, 4));
    assert(fmh_power_release(&g, FMH_POWER_ADC, true));
    assert(fmh_adc_begin(&a, &g, &ops, &m, UINT32_MAX-1, 5));
    assert(!fmh_power_can_idle(&g));
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 0, 5));
    assert(fmh_adc_step(&a, UINT32_MAX) == FMH_ADC_BUSY);
    assert(!fmh_adc_take(&a, &out) && out == 88);
    m.result = FMH_ADC_COMPLETE;
    assert(fmh_adc_step(&a, 0) == FMH_ADC_READY);
    assert(fmh_power_can_idle(&g) && m.stops == 1);
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 1, 5));
    assert(fmh_adc_take(&a, &out) && out == 2314);
    assert(!fmh_adc_take(&a, &out));

    assert(fmh_adc_begin(&a, &g, &ops, &m, 10, 5));
    unsigned polls = m.polls;
    assert(fmh_adc_step(&a, 15) == FMH_ADC_FAILED);
    assert(m.polls == polls && m.stops == 2 && fmh_power_can_idle(&g));
    assert(fmh_adc_begin(&a, &g, &ops, &m, 30, 5));
    assert(fmh_adc_step(&a, 29) == FMH_ADC_FAILED);
    assert(m.polls == polls && m.stops == 3);

    m.result = FMH_ADC_IO_ERROR;
    assert(fmh_adc_begin(&a, &g, &ops, &m, 40, 5));
    assert(fmh_adc_step(&a, 41) == FMH_ADC_FAILED);
    assert(m.stops == 4 && fmh_power_can_idle(&g));
    assert(fmh_adc_begin(&a, &g, &ops, &m, 50, 5));
    assert(fmh_adc_cancel(&a) == FMH_ADC_CANCELLED);
    assert(fmh_adc_cancel(&a) == FMH_ADC_CANCELLED && m.stops == 5);

    m.start_ok = false;
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 60, 5));
    assert(a.state == FMH_ADC_FAILED && m.stops == 6);
    m.start_ok = true; m.stop_ok = false; m.result = FMH_ADC_COMPLETE;
    assert(fmh_adc_begin(&a, &g, &ops, &m, 70, 5));
    assert(fmh_adc_step(&a, 71) == FMH_ADC_FAULT);
    assert(!fmh_adc_take(&a, &out) && !fmh_power_can_idle(&g));
    assert(!fmh_adc_begin(&a, &g, &ops, &m, 80, 5));
    fmh_power_lease other;
    fmh_power_init(&other, 0);
    assert(!fmh_adc_begin(&a, &other, &ops, &m, 80, 5));
    assert(!fmh_adc_recover(&a, false));
    assert(fmh_adc_recover(&a, true));
    m.stop_ok = true;
    assert(fmh_adc_begin(&a, &g, &ops, &m, 90, 5));
    assert(fmh_adc_cancel(&a) == FMH_ADC_CANCELLED);
    assert(fmh_power_can_idle(&g));
    puts("PASS ADC transaction: expiry, wrap, cancel, failure and cleanup fault");
    return 0;
}
