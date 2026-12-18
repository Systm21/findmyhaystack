# B85 power-management source compilation gate

This diagnostic compiles the **unchanged manufacturer PM demo** only. The stock B85 profile uses a timer-driven suspend, not a radio test or network-specific advertising. No SDK source is copied into this repository, no library is linked, and no executable image or downloadable artifact is produced. It is not a supported firmware build or a measured battery life result.

## Provenance and reproducibility

- External SDK: [`telink-semi/tc_platform_sdk` at `560fb334878028136150abfa3738a5af682349a7`](https://github.com/telink-semi/tc_platform_sdk/tree/560fb334878028136150abfa3738a5af682349a7).
- Exact stock options: [`cmake_configs/B85_Driver_Demo_cmake.json`](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/cmake_configs/B85_Driver_Demo_cmake.json), target `PM_Demo`.
- Vendor source: [`demo/vendor/PM_Demo`](https://github.com/telink-semi/tc_platform_sdk/tree/560fb334878028136150abfa3738a5af682349a7/demo/vendor/PM_Demo), `main.c`, `app.c`, `app_config.h`; source headers carry Apache-2.0 notices. No vendor redistribution is involved.
- API: [`chip/B85/drivers/lib/include/pm.h`](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/chip/B85/drivers/lib/include/pm.h).
- Container: `ghcr.io/telink-semi/telink-dev-tc32@sha256:b624c09e880cfc39d8d034062097b6bfeecab91c816fcc32fccd611eafe8d85a`, pinned to the same vendor image as the GPIO gate. Required GCC `-dumpversion`: `4.5.1.tc32-elf-1.5`.

Run the host verifier against a clean external checkout at the pinned revision:

```sh
python3 firmware/telink/check_pm_sdk.py --sdk-root /path/to/external-sdk
```

Then use the already-pinned GPIO CI container invocation with the same read-only `/sdk` and `/checks` mounts, tmpfs, no network/credentials, and invoke `/bin/bash /checks/compile_pm_container.sh` using the `/bin/bash` entrypoint and script path as argument. Do not mount writable host outputs. The compiler emits temporary relocatable objects; the script checks ELF32 little-endian relocatable TC32 format and checks the application's suspend API reference and the main unit's RC handler references. It never invokes linker, objcopy, firmware checker, or target execution.

## Actual PM source behavior

The selected stock preprocessor mode is `SUSPEND_32K_RC_WAKEUP`. Main selects the internal RC PM implementation (`blc_pm_select_internal_32k_crystal`); the SDK inline selector initializes `cpu_sleep_wakeup` and the time recovery handler to the RC variants. The application performs calibration and requests `SUSPEND_MODE` with `PM_WAKEUP_TIMER` using system-tick elapsed time corresponding to 1000 ms, not the long-sleep API's 32 kHz ticks. The stock source also includes alternative modes, including RF examples in inactive branches; this gate does not select or test them. `CURRENT_TEST` is zero in the unchanged vendor source; active LED/delay periods can dominate measured duty cycle. The return status from the wake API is not checked in this stock branch.

## Evidence boundaries and next measurements

The gate checks that real vendor C translation units compile and reference the stock RC suspend API. It does not confirm that the PM library resolves those references, that the silicon enters suspend, wake correctness, clock accuracy, actual current, RF behavior, battery capacity, or retention. The demo has no network compatibility or application functionality assertions. No modified device firmware is included. For separate authorized EVK evaluation, use the manufacturer's power-analysis procedure with calibrated measurement equipment, observing active and idle plateaus, supply leakage, current integration and wake latency over repeated cycles; record exact board, silicon stepping, supply, temperature, LED activity, debugger state and instrument sampling. These conditions must be controlled before any battery estimate is inferred. Header comments caution that RF circuitry needs reinitialization after suspend; this gate intentionally does not test RF.
