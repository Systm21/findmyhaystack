#ifndef FMH_ADC_SESSION_H
#define FMH_ADC_SESSION_H
#include "power_lease.h"
#include "tick_deadline.h"

/* Generic, task-context-only diagnostic measurement. The driver owns ADC
 * calibration, voltage references, settling, DMA and exclusive hardware access.
 * All callbacks must return promptly; no waiting loops inside callbacks.
 * Driver context and operations must remain valid until cleanup is complete. */
typedef enum {
    FMH_ADC_PENDING, FMH_ADC_COMPLETE, FMH_ADC_IO_ERROR
} fmh_adc_observation;
typedef struct {
    bool (*start)(void *context);
    fmh_adc_observation (*poll)(void *context, uint16_t *value);
    /* Must stop outstanding conversion/DMA and physically verify idle/off.
     * False latches the resource fault; caller must reset/recover hardware. */
    bool (*stop)(void *context);
} fmh_adc_ops;
typedef enum {
    FMH_ADC_IDLE = 0, FMH_ADC_BUSY, FMH_ADC_READY, FMH_ADC_FAILED,
    FMH_ADC_CANCELLED, FMH_ADC_FAULT
} fmh_adc_state;
typedef struct {
    fmh_adc_state state;
    fmh_power_lease *guard;
    const fmh_adc_ops *ops;
    void *context;
    fmh_tick_deadline deadline;
    uint16_t value;
} fmh_adc_session;

/* Zero-initialize once before using; never reinitialize a running session.
 * Every begin, step and cancel must occur in serialized task context.
 * Clock continuity and polling latency are platform obligations (see timer).
 * No ADC result is published until the stop callback confirms release. */
bool fmh_adc_begin(fmh_adc_session *s, fmh_power_lease *guard,
                   const fmh_adc_ops *ops, void *context,
                   uint32_t now, uint32_t timeout_ticks);
fmh_adc_state fmh_adc_step(fmh_adc_session *s, uint32_t now);
fmh_adc_state fmh_adc_cancel(fmh_adc_session *s);
/* Only after the owning driver has reset and physically verified ADC off.
 * The same power guard must remain valid while the fault is latched. */
bool fmh_adc_recover(fmh_adc_session *s, bool confirmed_off);
bool fmh_adc_take(fmh_adc_session *s, uint16_t *value);
#endif
