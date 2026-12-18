# CH592 one-shot ADC bench diagnostic (opt-in)

This module composes the existing CH592 ADC register service with its
calibration converter; no new register sequence is introduced. It supplies
the pinned SDK's `mDelaymS` settling function, validates request and optional
two-point calibration first, captures raw samples, reports millivolts only
when conversion succeeds, and refuses a second attempt after an acquisition
was requested. This diagnostic is not installed as a periodic monitor.

There is no main, boot hook, automatic ADC request, radio/HAL integration,
hardware control wiring, firmware image or production battery reporting.
Compilation requires `FMH_CH592_ADC_DIAGNOSTIC=1`. A separate physical bench
harness must establish all of the following before ever invoking
`fmh_ch592_adc_diag_run`:

- Explicit local physical owner initiation; the confirmation boolean is a
  caller contract, not hardware-attested authorization.
- Exact CH592 board, variant and supply node identified from board schematic
  and data sheet; supply remains within that board's allowed range.
- System clock configured consistently with the SDK's `FREQ_SYS`, and
  experimentally validated bounded settling delay of 1–10 nominal ms.
  This software bound does not establish physical settling time.
- ADC and touch-key peripheral exclusive ownership, ADC IRQ disabled, no
  initialized BLE/HAL, no concurrent ADC consumers, no interrupt reentry.
- Independent supply voltage measurement and physical power cutoff.
  The underlying ADC helper rejects active peripheral state and restores
  original powered-down configuration; real silicon cleanup and fault
  behavior still require measurement.

Raw mode (NULL calibration) retains five raw counts and reports zero mV.
For calibration, acquire independent reference voltages at safe points
bracketing the intended range using the same board/configuration. Validate
repeatability, intermediate points and temperature effects; raw counts from
clipped/unstable samples must not be used. Calibration mode returns valid
millivolts only on CALIBRATED; conversion rejection retains raw counts but
zero mV. Do not equate this voltage with cell voltage or percent charge
unless board wiring and transfer function justify that interpretation.

Measure baseline acquisition current, integrated charge, latency, return
to powered-down floor and timeout/failure behavior using an external
profiler. No actual current, voltage accuracy, battery-life improvement or
silicon behavior has been established by CI.

## Qualification

```sh
python3 firmware/wch/ch592_adc_check.py \
  --sdk-root external-ch592-sdk --cc "$cc" \
  --size "${cc%gcc}size" --nm "${cc%gcc}nm"
```

The check uses pinned SDK provenance and existing source-cleanliness guards,
runs eight host scenarios with synthetic registers and actual conversion
logic under UndefinedBehaviorSanitizer, verifies compile-time opt-in, then
partially links the diagnostic modules as an RV32 relocatable object. It
requires only the expected ADC and delay SDK symbols (plus allowable C
runtime helpers) and compiles the corresponding unchanged vendor providers
separately. No target executable, SDK archive link, upload, flash or real
hardware execution is performed.

Source revision: [WCH CH592 SDK d839fa1749](https://github.com/openwch/ch592/tree/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/SRC/StdPeriphDriver),
notably `CH59x_adc.c`, `CH59x_sys.c`, and declarations in `inc`.
