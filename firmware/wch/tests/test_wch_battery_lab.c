#include "CH59x_common.h"
#include "../wch_battery.h"
#include <assert.h>
#include <stdio.h>
#include <stddef.h>

uint8_t R8_ADC_CFG, R8_ADC_CHANNEL, R8_ADC_INT_FLAG, R8_ADC_CTRL_DMA,
    R8_ADC_DMA_IF, R8_TKEY_CFG, R8_TKEY_CONVERT;
uint16_t R16_ADC_DATA;
uint32_t R32_ADC_SCAN_CFG2;
static uint8_t convert_reg;
static unsigned conversions, freeze_after, init_calls, settle_calls, accesses;
static bool missing_eoc;

uint8_t *fake_convert_register(void)
{
    ++accesses;
    if ((convert_reg & RB_ADC_START) && (R8_ADC_CFG & RB_ADC_POWER_ON) &&
        conversions < freeze_after) {
        convert_reg &= (uint8_t)~RB_ADC_START;
        R8_ADC_INT_FLAG = missing_eoc ? 0 : RB_ADC_IF_EOC;
        R16_ADC_DATA = (uint16_t)(2000 + conversions++);
    }
    return &convert_reg;
}

void ADC_InterBATSampInit(void)
{
    ++init_calls;
    R8_ADC_CFG = RB_ADC_POWER_ON | 2;
    R8_ADC_CHANNEL = 14;
    convert_reg &= (uint8_t)~RB_ADC_PGA_GAIN2;
}

static void settle(void) { ++settle_calls; }

static void reset(void)
{
    R8_ADC_CFG = 0x20;
    R8_ADC_CHANNEL = 7;
    convert_reg = RB_ADC_PGA_GAIN2;
    R8_ADC_INT_FLAG = R8_ADC_CTRL_DMA = R8_ADC_DMA_IF = R8_TKEY_CFG = R8_TKEY_CONVERT = 0;
    R32_ADC_SCAN_CFG2 = 0;
    init_calls = settle_calls = accesses = conversions = 0;
    freeze_after = 10;
    missing_eoc = false;
}

static void restored(void)
{
    assert(R8_ADC_CFG == 0x20 && R8_ADC_CHANNEL == 7);
    assert(convert_reg == RB_ADC_PGA_GAIN2);
}

static void zeroed(const uint16_t *samples)
{
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i) assert(!samples[i]);
}

int main(void)
{
    uint16_t samples[FMH_WCH_BATTERY_SAMPLES];
    reset();
    assert(fmh_wch_battery_lab_read(settle, samples));
    assert(init_calls == 1 && settle_calls == 1 && conversions == 6);
    for (unsigned i = 0; i < FMH_WCH_BATTERY_SAMPLES; ++i)
        assert(samples[i] == 2001 + i);
    restored();

    for (unsigned fail = 0; fail < 6; ++fail) {
        reset();
        freeze_after = fail;
        assert(!fmh_wch_battery_lab_read(settle, samples));
        assert(accesses < 4200 && conversions == fail);
        restored();
        zeroed(samples);
    }
    reset();
    missing_eoc = true;
    assert(!fmh_wch_battery_lab_read(settle, samples));
    restored();
    zeroed(samples);

    for (unsigned busy = 0; busy < 8; ++busy) {
        reset();
        switch (busy) {
            case 0: R8_ADC_CFG |= RB_ADC_POWER_ON; break;
            case 1: convert_reg |= RB_ADC_START; break;
            case 2: R8_ADC_INT_FLAG = RB_ADC_IF_EOC; break;
            case 3: R8_ADC_CTRL_DMA = 1; break;
            case 4: R8_ADC_DMA_IF = RB_ADC_IF_DMA_END; break;
            case 5: R32_ADC_SCAN_CFG2 = RB_ADC_IE_SCAN_END; break;
            case 6: R8_TKEY_CFG = RB_TKEY_AUTO_EN; break;
            case 7: R8_TKEY_CONVERT = RB_TKEY_START; break;
        }
        assert(!fmh_wch_battery_lab_read(settle, samples));
        assert(!init_calls && !settle_calls);
        zeroed(samples);
    }
    reset();
    assert(!fmh_wch_battery_lab_read(NULL, samples));
    assert(!fmh_wch_battery_lab_read(settle, NULL));
    assert(!init_calls);
    puts("PASS lab ADC control flow: settling, discard, busy, timeout, cleanup");
}
