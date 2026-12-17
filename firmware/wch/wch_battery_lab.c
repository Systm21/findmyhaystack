/* Compile-only CH592 lab interface. No BLE or application integration. */
#include "CH59x_common.h"
#include "wch_battery.h"

_Static_assert(RB_ADC_DATA == FMH_WCH_ADC_MAX, "ADC resolution mismatch");

/* An iteration bound, NOT a calibrated wall-clock timeout. Unlike the SDK
 * single-conversion helper, this cannot wait forever on the START bit. */
#define ADC_POLL_LIMIT 4096u

static bool convert(uint16_t *raw)
{
    R8_ADC_CONVERT |= RB_ADC_START;
    for (unsigned n = 0; n < ADC_POLL_LIMIT; ++n) {
        if (!(R8_ADC_CONVERT & RB_ADC_START)) {
            if (!(R8_ADC_INT_FLAG & RB_ADC_IF_EOC)) return false;
            *raw = (uint16_t)(R16_ADC_DATA & RB_ADC_DATA);
            return true;
        }
    }
    return false;
}

bool fmh_wch_battery_lab_read(void (*settle)(void),
    uint16_t samples[FMH_WCH_BATTERY_SAMPLES])
{
    if (!settle || !samples) return false;
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i) samples[i] = 0;
    /* Do not borrow a powered ADC or touch-key peripheral; never interrupt
     * an active conversion, DMA operation, pending result or scan IRQ. */
    if ((R8_ADC_CFG & RB_ADC_POWER_ON) ||
        (R8_ADC_CONVERT & RB_ADC_START) ||
        (R8_ADC_INT_FLAG & RB_ADC_IF_EOC) ||
        R8_ADC_CTRL_DMA ||
        (R8_ADC_DMA_IF & (RB_ADC_IF_DMA_END | RB_ADC_IF_END_ADC)) ||
        (R32_ADC_SCAN_CFG2 & (RB_ADC_IE_SCAN_END | RB_ADC_IF_SCAN_END)) ||
        (R8_TKEY_CFG & (RB_TKEY_PWR_ON | RB_TKEY_AUTO_EN | RB_TKEY_DMA_EN)) ||
        (R8_TKEY_CONVERT & RB_TKEY_START))
        return false;

    uint8_t cfg = R8_ADC_CFG;
    uint8_t channel = R8_ADC_CHANNEL;
    uint8_t gain = R8_ADC_CONVERT & RB_ADC_PGA_GAIN2;
    /* Vendor uses internal VBAT channel, single-ended, -12 dB gain.
     * This routine powers up ADC and clears the already-off TKEY power bit. */
    ADC_InterBATSampInit();
    settle();
    uint16_t discarded;
    bool ok = convert(&discarded);
    for (unsigned i = 0; ok && i < FMH_WCH_BATTERY_SAMPLES; ++i)
        ok = convert(&samples[i]);

    /* Clear START and completion flag, restore channel and gain, and return
     * to the original (powered-down) ADC configuration even on timeout. */
    R8_ADC_CONVERT = gain;
    R8_ADC_CHANNEL = channel;
    R8_ADC_CFG = cfg;
    if (!ok)
        for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i) samples[i] = 0;
    return ok;
}
