#ifndef FMH_WCH_BATTERY_H
#define FMH_WCH_BATTERY_H

#include <stdbool.h>
#include <stdint.h>

#define FMH_WCH_ADC_MAX 4095u
#define FMH_WCH_BATTERY_SAMPLES 5u

/* Two measured points on the same board, input path, and ADC configuration.
 * No factory values assumed. Values must bracket the intended measurement. */
typedef struct {
    uint16_t low_raw, high_raw;
    uint16_t low_mv, high_mv;
    uint16_t max_spread_raw;
} fmh_wch_battery_calibration;

/* Returns millivolts of the calibrated input, not state of charge.
 * Output is zero on failure. Rejects unstable/saturated/out-of-range data. */
bool fmh_wch_battery_convert(const fmh_wch_battery_calibration *cal,
    const uint16_t samples[FMH_WCH_BATTERY_SAMPLES], uint16_t *mv);

/* Standalone lab-only CH592 ADC service. NOT safe to call while BLE/HAL or any
 * other ADC/TKEY user can run. Caller owns the ADC, ADC IRQ must be disabled,
 * clock and supply must be configured, and no concurrent access is allowed.
 * settle() must provide a board-validated bounded settling delay.
 * No default calibration. No periodic timer. Returns raw counts, not voltage.
 * On failure discard the complete sample array. */
bool fmh_wch_battery_lab_read(void (*settle)(void),
    uint16_t samples[FMH_WCH_BATTERY_SAMPLES]);

#endif
