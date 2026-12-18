# Renesas DA14531 qualification plan

**Status: documentation and qualification tooling prepared.** No DA14531 adapter,
compiled SDK example, flashable image, measured current, or location-network
support is available. SDK6 is an externally obtained dependency; do not
commit it or a linked image. This plan covers ordinary non-location laboratory
diagnostics and independent hardware measurements, not location-network
payloads, credentials or identity changes.

## Hardware and development constraints

| Item | Confirmed manufacturer specification / implication |
| --- | --- |
| CPU | Arm Cortex-M0+, 16 MHz, SWD. A different target from WCH RV32 and Nordic M4; build with the proper Cortex-M0+ startup, ABI and linker configuration. |
| Memory | 48 KiB system RAM, 32 KiB one-time-programmable (OTP), 144 KiB ROM. The stack and application compete for RAM; do not equate total RAM with application space. |
| Variants | DA14531-00 and DA14531-01 are pin-compatible but have different ROM configurations. The -01 is peripheral-focused; verify the exact silicon before selecting a SDK target or measuring RAM. |
| Boot | The bare SoC executes application code in RAM, not in external flash. Code may be loaded from external serial memory when OTP is unprogrammed. The DA14531MOD module includes 1 Mbit (128 KiB) SPI flash. Prefer a reversible RAM development session or documented module flash workflow; never use OTP in development. |
| Power | Integrated buck/boost converter; datasheet buck input 1.8–3.6 V, boost input 1.1–1.65 V. The DA14531MOD module is specified for 1.8–3.6 V. Verify schematic and selected power mode before energizing a board. |
| Interfaces | Two general-purpose timers, ADC, GPIO, I2C, SPI, UART. Pin availability and functions depend on package/board; check physical owner controls and debug pins before committing a board design. |

Sources: [DA14531 datasheet, Rev. 3.8](https://www.renesas.com/en/document/dst/da14531-datasheet?r=529181),
[DA14531MOD datasheet, Rev. 3.5](https://www.renesas.com/en/document/dst/da14531-module-datasheet?r=1616786),
[UM-B-119 memory/boot architecture](https://lpccs-docs.renesas.com/UM-B-119_DA14585-DA14531_SW_Platform_Reference/User_guides/User_guides.html)
and [serial boot documentation](https://lpccs-docs.renesas.com/UM-B-119_DA14585-DA14531_SW_Platform_Reference/Appendix/booting_from_serial.html).

Cost comparison must include flash, crystal(s), antenna/matching, supply
components, board assembly and programmer, not only the bare SoC quotation.
An integrated module avoids some RF and assembly work. Actual quotes for
the chosen variant/module and quantity have not been verified.

## SDK acquisition and licensing

- Use the manufacturer [DA14531 software/tools page](https://www.renesas.com/en/products/da14531?page=2&tab=software-tools).
  Renesas lists SDK6 **6.0.24.1464** (May 2025) as an available version;
  this is a candidate reproducibility baseline, not a claim that it is the
  newest available package. Record the SDK ZIP's SHA-256, exact accepted
  license revision and exact toolchain/build versions after lawful download.
- Renesas officially supports GCC and Keil; the
  [e2 studio guide](https://lpccs-docs.renesas.com/e2_studio_sdk6_getting_started/Importing/Importing.html)
  states SDK6 6.0.24.1464 requires e2 studio 2025-04 or newer.
  The [LLVM toolchain guide](https://lpccs-docs.renesas.com/e2_studio_sdk6_getting_started/LLVM_Toolchain/LLVM_Toolchain.html)
  also documents GNU Arm and LLVM support. Start with the vendor-supported
  project configuration, not an invented headless compiler invocation.
- Official [SDK6 examples](https://github.com/renesas/ble-sdk6-examples/tree/436bd07e9d6a316f58bd8da12695891bcbcf8cd4)
  are pin-able independently at commit
  `436bd07e9d6a316f58bd8da12695891bcbcf8cd4`. Its
  [README](https://github.com/renesas/ble-sdk6-examples/blob/436bd07e9d6a316f58bd8da12695891bcbcf8cd4/Readme.md)
  explicitly requires an account and license acceptance to obtain SDK6.
  One inspected [example file](https://github.com/renesas/ble-sdk6-examples/blob/436bd07e9d6a316f58bd8da12695891bcbcf8cd4/interfaces/wakeup-button/src/user_wakeup.c)
  carries MIT terms. This does **not** establish licensing for the whole
  repository, SDK, ROM interfaces, libraries, tools or linked firmware.
- The SDK ZIP and actual agreement were not inspected here. Review every
  dependency's redistribution rights and project AGPL compatibility before
  including SDK source, libraries or distribution of linked firmware. Keep
  public CI network- and SDK-independent pending that review. Initially use
  an authorized local developer installation for SDK qualification; do not
  add download credentials, accept agreements automatically or use mirrors.

## Offline preflight and compile-only qualification

These independent, SDK-free tools serve as initial gate checks:

- `check_arm_baseline.py` invokes GNU Arm Embedded GCC to compile
  `arm_abi_probe.c` for the Cortex-M0+ and checks its relocatable ELF
  architecture, EABI version, Thumb ISA and calling convention. The source
  is freestanding and uses no SDK, drivers or board settings. The check
  does not link, run, flash or establish hardware/SDK compatibility.
- `check_local_sdk.py` checks the documented SDK6 peripheral project
  layout of a locally supplied, authorized SDK root. It requires the
  Blinky, Timer0 General, Battery Level and SPI Flash example directories
  with Keil project files. It does not infer a supported SDK version or
  validate a license, nor invoke any SDK code. Optionally compare an SDK
  archive with a locally recorded SHA-256; matching a caller-supplied hash
  is not manufacturer authenticity or verification of the extracted tree.
  The paths are from the
  [UM-B-119 peripheral example documentation](https://lpccs-docs.renesas.com/UM-B-119_DA14585-DA14531_SW_Platform_Reference/Peripheral%20Example%20Applications/Peripheral%20Example%20Applications.html).

Run from the repository root with Python 3.10+ and the GNU Arm toolchain
installed; for a generic Ubuntu CI runner the distribution packages
`gcc-arm-none-eabi` and `binutils-arm-none-eabi` supply the probe tools.
This is not a replacement for the vendor-supported SDK6 toolchain.

```sh
python3 -m unittest discover -s firmware/da14531/tests -v
python3 firmware/da14531/check_arm_baseline.py
python3 firmware/da14531/check_local_sdk.py --sdk-root /path/to/authorized/SDK6
```

Unit tests exercise parser logic and preflight with synthetic objects,
attributes, example directories and archive hashes. They do not establish
a successful cross-compilation or SDK build. The current development
environment contains neither GNU Arm Embedded nor an authorized SDK6
checkout; verify both in the respective CI and local licensed gates.
The archive check additionally accepts `--archive PATH --expected-sha256 HASH`
as a pair. It never downloads anything; do not share license credentials
or vendor SDK files.

### Portable timer and power-lease integration link fixture

`arch_selftest.c` exercises the existing portable time-deadline and power
lease implementations as an ordinary C function. It uses synthetic ticks,
checks rollover/expiration and ambiguity, and verifies that a logical clock
failure or failed release cannot make an outstanding resource appear idle.
No actual peripheral, radio or sleep configuration occurs.

The host executes the self-test, while the independent Cortex-M0+ check links
the same function and actual portable implementations as a freestanding,
**non-bootable synthetic fixture**. The linker specification deliberately
uses an unrelated synthetic region, not the silicon memory map. There is
no reset handler, vector table, stack initialization, device header,
board startup, hardware timer or vendor SDK. A small fixture-only helper
source provides compiler-generated memory-clear/copy entry points following
the [Arm runtime ABI](https://github.com/ARM-software/abi-aa/blob/main/rtabi32/rtabi32.rst);
it is not a replacement C library or a DA14531 runtime. The check rejects
unexpected architecture, unresolved symbols, writable or out-of-region
load segments and non-Thumb entry. The temporary ELF is neither bootable
nor retained, converted or exported.

Run from the repository root:

```sh
python3 -m unittest discover -s firmware/da14531/tests -v
python3 firmware/da14531/check_arch_integration.py --host
python3 firmware/da14531/check_arch_integration.py
```

The host check uses a C11 compiler available as `cc`; the cross-link check
requires the same GNU Arm compiler/readelf as the ABI baseline. The portable
logic host test and synthetic ELF validator unit tests passed locally.
Actual Arm compile/link and execution were not possible in the local
environment (no GNU Arm toolchain or SDK); the cross-link gate is intended
for CI, not as evidence of actual MCU support or current consumption.

### Exact SDK6 sample selection preflight

The [vendor's Blinky instructions](https://lpccs-docs.renesas.com/UM-B-117-DA14531-Getting-Started-With-The-Pro-Development-Kit/07_Your_First_Applications/Your_First_Applications.html)
confirm the exact Keil project file:

```text
projects/target_apps/peripheral_examples/blinky/Keil_5/blinky.uvprojx
```

The example is designed for ordinary LED/UART laboratory diagnostics.
Renesas supplies the project as part of SDK6, not an independently
redistributable standalone source tree. Public SDK6 examples still require
the licensed SDK download. The publicly documented
[Zephyr DA14531 Pmod shield](https://docs.zephyrproject.org/latest/boards/shields/renesas_us159_da14531evz/doc/index.html)
requires another Zephyr host MCU and an HCI-capable module image, so is
not evidence of a native DA14531 Zephyr SDK.

Use the new `preflight_blinky.py` after obtaining the SDK through Renesas:

```sh
python3 firmware/da14531/preflight_blinky.py --sdk-root /path/to/authorized/SDK6 inventory
```

This reports the SHA-256 of the specific project XML and exact Keil target,
device, and toolset metadata from the file. Review the project against the
vendor documentation and actual board, and record the selected values
locally. A later check compares those expected values:

```sh
python3 firmware/da14531/preflight_blinky.py --sdk-root /path/to/authorized/SDK6 preflight \
  --expected-project-sha256 "$BLINKY_PROJECT_SHA256" \
  --target "$KEIL_TARGET" --device "$KEIL_DEVICE" --toolset "$KEIL_TOOLSET" \
  --authorized-sdk
```

The attestation option means the developer has independently reviewed access
and build rights. It is not a license verifier. The check rejects missing,
changed, malformed or external project files, mismatched selections and
unsupported device metadata. Generic DA14531 device metadata does not
establish the -00/-01 silicon variant; verify that separately. The project
digest does not establish SDK tree integrity, version or vendor provenance.
A new project schema or generic target label may require reviewing and
updating the inventory parser for that licensed SDK release.

This tool runs neither Keil nor vendor build hooks. Once metadata and SDK
license gates pass, manually inspect build options including scatter file,
compiler, debug settings and any project custom commands, select the
correct target in Keil and perform the documented build-only action (F7).
Keep build output and SDK files local; verify zero compile/link errors and
review map/ELF architecture and memory usage before debugging or loading the
example to any hardware. The test suite checks synthetic project metadata
and fail-closed behavior; no actual licensed project or build is available
here.

## Prioritized qualification gates

1. **Non-radio reproducible build (P0).** Obtain licensed SDK6, record its
   checksum, select a DA14531-00/-01 target matching the board and use the
   manufacturer [Blinky project](https://lpccs-docs.renesas.com/UM-B-117-DA14531-Getting-Started-With-The-Pro-Development-Kit/07_Your_First_Applications/Your_First_Applications.html)
   under `projects/target_apps/peripheral_examples/blinky/Keil_5` (documented
   Keil path). Verify clean build, archive/map/ELF architecture, section layout
   and actual headroom including stack/heap; use an authorized RAM download
   on owned hardware, then confirm debugger attachment, LED and heartbeat.
   Capture release-mode map and toolchain reports. No SDK code or binaries
   are to be committed as part of this test.
2. **SDK event and timer contract (P0).** The SDK owns the event loop and
   sleep decisions. The [SDK6 introduction](https://lpccs-docs.renesas.com/Tutorial_SDK6/introduction.html)
   recommends user code in event handlers, not editing its main loop.
   Establish tick duration, supported callback lifetime, cancellation and
   restart semantics, timeout/error observations, missed ticks, and reset
   handling. Qualify against a reference clock, repeated sleep/wake cycles,
   and boundary conditions. Do not copy Nordic's interrupt semantics into SDK6.
3. **Storage/power interruption (P1).** On a module with rewritable external
   flash, obtain the exact flash geometry and board wiring from the
   manufacturer; reserve explicit non-overlapping regions outside the boot
   image and vendor metadata. Test erased, invalid, torn and repeated writes
   on an expendable lab sector. Define valid generation/checksum and recovery
   semantics; minimize unnecessary writes only after wear tests. A bare
   DA14531 without flash has no equivalent of the WCH DataFlash backend.
   Never store mutable state in OTP.
4. **Battery instrumentation (P1).** The vendor's
   [battery ADC example](https://lpccs-docs.renesas.com/UM-B-119_DA14585-DA14531_SW_Platform_Reference/Peripheral%20Example%20Applications/Peripheral%20Example%20Applications.html)
   is documented at `projects/target_apps/peripheral_examples/adc/batt_lvl`.
   Inspect the selected board's ADC input range and measurement path,
   characterize rail vs. real battery voltage, compare calibrated readings with
   a multimeter, verify timeout behavior and return the peripheral to its
   original configuration. Report voltage and uncertainty rather than
   fictitious battery percentage. No runtime ADC use is currently enabled.
5. **Sleep/RTC (P1).** Qualify default SDK extended sleep before exploring
   deeper modes. The [sleep mode overview](https://lpccs-docs.renesas.com/DA14531_Sleep_Mode/sleepmodes_overview.html)
   describes optional RAM retention and different wake sources. Deep sleep can
   alter retention and require boot work; hibernation stops clocks and only
   has external GPIO wake-up on supported pins. Therefore neither the lowest
   hibernation number nor an assumed RTC wake during hibernation is suitable
   for a periodic workload estimate. Preserve SDK clock/stack ownership.
   Verify timer wakes, stack/data retention, boot latency, recovery from
   stalled clock or lost power and owner-controlled reset before integration.
6. **Optional isolated BLE SDK contract (P2).** Use an unmodified vendor
   diagnostic in a controlled lab with a neutral fixed non-location payload
   and normal device identity. Check acceptance versus observed start/stop,
   timeout and shutdown, and independently verify absence of unintended RF
   after stop. Do not use any third-party positioning network or credentials.
   Owner control, disabling and unwanted-tracker safety verification are
   separate release prerequisites, not proven by a successful SDK build.

## Measurement method and realistic expectations

At 3 V, the bare-SoC datasheet reports typical 3.5 mA TX and 2.2 mA RX at
0 dBm with DC/DC, and a 270 nA buck clockless-hibernation figure. The module
datasheet instead reports 1.8 µA sleep with RAM retained, 4 mA TX and 2 mA RX.
These values have different scopes and conditions, and are not directly
usable as an average current or a battery lifetime prediction.

Use a current profiler on the SoC/module supply, separate debugger and
board/peripheral consumption, disable diagnostic output/LEDs when comparing
equivalent workload runs, and record supply voltage and temperature.
Follow the appropriate development kit's documented measurement setup.
Measure active and sleep charge, startup time/charge, calibration and
periodic event overhead; integrate measured charge over a complete workload
cycle and compare repeated baselines with errors and uncertainty. Report
average current and measured conditions. Neither savings nor runtime have
been established for this project.

Further references: [DA14531 Pro development kit tools](https://lpccs-docs.renesas.com/UM-B-117-DA14531-Getting-Started-With-The-Pro-Development-Kit/06_Software_Development_Tools/Software_Development_Tools.html),
[UM-B-119 SDK platform manual](https://lpccs-docs.renesas.com/UM-B-119_DA14585-DA14531_SW_Platform_Reference/User_guides/User_guides.html).
