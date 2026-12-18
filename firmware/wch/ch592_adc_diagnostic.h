#ifndef FMH_CH592_ADC_DIAGNOSTIC_H
#define FMH_CH592_ADC_DIAGNOSTIC_H
#include "wch_battery.h"

typedef enum {
    FMH_ADC_DIAG_INVALID_REQUEST,
    FMH_ADC_DIAG_ALREADY_ATTEMPTED,
    FMH_ADC_DIAG_ACQUISITION_FAILED,
    FMH_ADC_DIAG_RAW_ONLY,
    FMH_ADC_DIAG_CALIBRATION_REJECTED,
    FMH_ADC_DIAG_CALIBRATED
} fmh_ch592_adc_diag_status;

typedef struct {
    uint16_t raw[FMH_WCH_BATTERY_SAMPLES];
    uint16_t millivolts;
} fmh_ch592_adc_diag_result;

/* Bench only: explicit local physical initiation with independently verified
 * board-safe supply, configured SDK system clock, ADC IRQ disabled, and
 * exclusive ownership of ADC/TKEY. No BLE/HAL or concurrent access.
 * The boolean is a caller contract, not hardware-attested authorization.
 * Settle_ms is a board-validated nominal 1..10 ms SDK delay.
 * NULL calibration acquires raw counts for calibration. A supplied
 * calibration must describe the same input path/config and bracket voltage.
 * One valid attempt per boot; no periodic collection or automatic retry.
 * All outputs zero on acquisition failure; raw counts retained when
 * conversion rejects; millivolts valid ONLY on CALIBRATED.
 * No ADC or TKEY use if options are invalid before the first attempt. */
fmh_ch592_adc_diag_status fmh_ch592_adc_diag_run(bool local_owner_confirmed,
    uint16_t settle_ms, const fmh_wch_battery_calibration *cal,
    fmh_ch592_adc_diag_result *result);

#endif
