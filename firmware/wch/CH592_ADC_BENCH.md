# CH592 voltage diagnostic: complete non-radio link target

The existing one-shot ADC service now has a standalone entry point for the
pinned CH592 SDK. It initializes the vendor reference clock and the PA5
reference PM button, waits for a new stable local press after stable release,
then calls the existing bounded ADC routine once in **raw mode**. ADC IRQ is
disabled before acquisition. There is no Bluetooth stack, location data,
calibration assumption, automatic retry, sleep entry, or flashing support.
The debug status and five raw samples are retained for independent inspection.

Only for a supervised bench using the verified reference wiring, a safe
regulated supply, independently accessible cutoff, and verified clock and
ADC settling behavior. The four nominal milliseconds of settling are not a
verified physical time or calibration. Raw counts are not voltage or SOC.
The terminal state spins; this is not a low-power operating mode. Do not use
it as a deployed battery monitor. Follow the constraints in
`ch592_adc_diagnostic.md`. No chip has been physically tested here.

The CI check links a temporary ELF using the original SDK startup and linker,
checks its memory regions, debug fields, expected symbols and absence of
selected radio/application entry points. It discards the ELF and never
executes, exports or flashes it. It is not proof of actual peripheral
behavior. The separate host diagnostic tests continue to exercise timeout,
invalid requests and cleanup. This target is independent of tracker firmware.
