/* Experimental supply-voltage measurement. Only for verified direct-battery boards.
 * One channel, no burst or oversampling; the SAADC is disabled after each read.
 * Tested on a host for conversion logic; hardware validation is required.
 */
#include "nrf.h"
#include "platform.h"
#include "battery_model.h"

/* Static RAM prevents a timed-out DMA transaction from referring to a stack frame. */
static volatile int16_t sample __attribute__((aligned(4)));

static bool wait_event(volatile uint32_t *event)
{
    uint32_t attempts = 200000u;
    while (*event == 0 && attempts != 0)
        --attempts;
    return *event != 0;
}

uint16_t battery_supply_mv(void)
{
    bool valid = false;
    NRF_SAADC->ENABLE = 0;
    NRF_SAADC->INTENCLR = 0xFFFFFFFFu;

    /* Only channel zero is enabled; avoid multi-channel SAADC power errata. */
    for (unsigned i = 0; i < sizeof(NRF_SAADC->CH) / sizeof(NRF_SAADC->CH[0]); ++i)
    {
        NRF_SAADC->CH[i].PSELP = 0;
        NRF_SAADC->CH[i].PSELN = 0;
    }
    NRF_SAADC->CH[0].PSELP = SAADC_CH_PSELP_PSELP_VDD << SAADC_CH_PSELP_PSELP_Pos;
    NRF_SAADC->CH[0].CONFIG =
        (SAADC_CH_CONFIG_GAIN_Gain1_6 << SAADC_CH_CONFIG_GAIN_Pos) |
        (SAADC_CH_CONFIG_TACQ_10us << SAADC_CH_CONFIG_TACQ_Pos) |
        (SAADC_CH_CONFIG_REFSEL_Internal << SAADC_CH_CONFIG_REFSEL_Pos);
    NRF_SAADC->RESOLUTION = SAADC_RESOLUTION_VAL_12bit << SAADC_RESOLUTION_VAL_Pos;
    NRF_SAADC->OVERSAMPLE = 0;
    NRF_SAADC->SAMPLERATE = 0; /* Trigger each sample with TASKS_SAMPLE. */
    sample = 0;
    NRF_SAADC->RESULT.PTR = (uint32_t)(uintptr_t)&sample;
    NRF_SAADC->RESULT.MAXCNT = 1;
    NRF_SAADC->EVENTS_STARTED = 0;
    NRF_SAADC->EVENTS_END = 0;
    NRF_SAADC->EVENTS_STOPPED = 0;

    NRF_SAADC->ENABLE = SAADC_ENABLE_ENABLE_Enabled;
    NRF_SAADC->TASKS_START = 1;
    if (wait_event(&NRF_SAADC->EVENTS_STARTED))
    {
        NRF_SAADC->TASKS_SAMPLE = 1;
        valid = wait_event(&NRF_SAADC->EVENTS_END) && NRF_SAADC->RESULT.AMOUNT == 1;
    }
    NRF_SAADC->EVENTS_STOPPED = 0;
    NRF_SAADC->TASKS_STOP = 1;
    bool stopped = wait_event(&NRF_SAADC->EVENTS_STOPPED);
    NRF_SAADC->ENABLE = 0;
    NRF_SAADC->CH[0].PSELP = 0;
    __DMB();

    return valid && stopped ? fmh_saadc_to_mv(sample) : 0;
}
