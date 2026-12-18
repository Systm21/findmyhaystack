# WCH CH592 / CH582 port assessment (not a firmware target)

Status: research and interface preparation only. There is no flashable WCH
image, board support package, or claim of network compatibility in this tree.
The CH592 is the first candidate; the CH582 has its own SDK and requires
separate verification. No WCH SDK code or binaries have been copied here.

## SDK and engineering checkpoints

The vendor's CH592 Broadcaster example initializes the BLE library and HAL,
registers a TMOS event handler and starts the broadcaster role. The shared
application's new `FMH_EXTERNAL_MAIN` option is intended to let a future
adapter own the platform's run loop, using `fmh_app_init()` after the stack is
ready and `fmh_app_step()` from task context.

| Area | Vendor reference / open checkpoint |
| --- | --- |
| Radio initialization | `CH59x_BLEInit`, `HAL_Init`, TMOS and GAP role lifecycle; verify initialization completion before app startup. |
| Advertising | Broadcaster example and `GAPRole_SetParameter`; verify operation completion, return values, data ownership and safe error handling before implementing the interface. |
| Address handling | `GAP_ConfigDeviceAddr` documents the supplied address only for static or private non-resolvable types. The existing Nordic public-address path cannot be assumed equivalent. Do not silently substitute a different type or rewrite protocol data. |
| Timing | TMOS event scheduler; check timer resolution, bounded periods, missed events and sleep clock accuracy against the shared application. |
| Sleep | Vendor HAL sleep example and board-specific power circuitry; characterize current and verify that power modes preserve required state. |
| Storage | Reserve a non-overlapping erase region in the actual linker/flash layout; validate interrupted writes, wear and reset recovery. |
| Battery | Initially return unknown until a safe board-specific measurement and calibration are established. |
| Crypto | Check actual RISC-V toolchain, RAM/stack headroom and existing crypto library portability; use independent known-answer tests. |

## Sources and licensing

- [CH592 vendor SDK](https://github.com/openwch/ch592)
- [Broadcaster example](https://github.com/openwch/ch592/tree/main/EVT/EXAM/BLE/Broadcaster)
- [CH592 BLE API header](https://github.com/openwch/ch592/blob/main/EVT/EXAM/BLE/LIB/CH59xBLE_LIB.h)
- [HAL sleep example](https://github.com/openwch/ch592/blob/main/EVT/EXAM/BLE/HAL/SLEEP.c)
- [CH582/CH583 vendor SDK](https://github.com/openwch/ch583)

The CH592 repository includes an Apache-2.0 LICENSE, but individual SDK
headers and examples also contain WCH-hardware-specific use terms. The
FindMyHaystack project uses AGPL-3.0. Check the precise SDK revision and all
linked library terms before distributing a combined firmware; the repository
license alone does not establish that redistribution is permitted. Keep SDK
files external until that review is complete. Pin the SDK and compiler
revisions before a reproducible build is added.

## Acceptance gates

1. Build a minimal SDK example with the vendor-supported toolchain.
2. Validate the SDK's address semantics and asynchronous operations in a lab
   before designing the adapter. If incompatible, keep the platform unsupported.
3. Run shared host tests plus target-specific tests of timer, power and storage.
4. Verify network compatibility and unwanted-tracker protections on owned
   hardware, without relaxing or bypassing safety features.
5. Measure average and peak current against the validated Nordic firmware under
   the same existing settings and supply conditions. Do not publish battery-life
   claims or include it in Studio/release artifacts before qualification.

## Reproducible declaration check (CH592)

The first compile-only gate pins the vendor SDK to
[`d839fa17492cc62d29eef2d2b7e44a6725a23e32`](https://github.com/openwch/ch592/commit/d839fa17492cc62d29eef2d2b7e44a6725a23e32).
It checks the declarations for TMOS task registration, timer and event widths,
BLE role lifecycle, and the API signatures used by the planned adapter.
It does not invoke them or assert that public address changes are supported.

For an external Git checkout of the SDK and a host GCC compiler:

```sh
git clone https://github.com/openwch/ch592.git /path/to/ch592
git -C /path/to/ch592 checkout d839fa17492cc62d29eef2d2b7e44a6725a23e32
python3 firmware/wch/check_sdk.py --sdk-root /path/to/ch592
```

The checker rejects a different Git revision or changes to the tracked header.
For diagnostic use only, `--header-only /path/to/CH59xBLE_LIB.h` checks a
standalone vendor header without verifying Git provenance. The optional
`--cc` flag selects a GCC-compatible compiler executable. The CI workflow runs
only on WCH or shared-core changes to `develop`; no files from the vendor SDK are
uploaded as build artifacts or added to the main release pipeline.

The header-only check passed with host GCC against the header retrieved from
the pinned SDK revision. This is **not** a RISC-V build: a supported target
compiler, linker map, SDK example compilation and on-board validation are
still needed before implementing or enabling a device-specific radio driver.

## RV32 architecture compile gate

CH592 uses a QingKe core implementing RV32IMAC. The independent RV32 job
uses standard GNU RISC-V GCC on Ubuntu 24.04, with Picolibc headers, rather
than using a WCH-specific startup or interrupt ABI. The SDK and this toolchain
are not shipped in the project. CI records actual installed compiler and
library package versions. See the [Ubuntu cross compiler](https://packages.ubuntu.com/noble/gcc-riscv64-unknown-elf)
and [Picolibc documentation](https://github.com/picolibc/picolibc/blob/main/doc/using.md).

```sh
sudo apt-get install gcc-riscv64-unknown-elf binutils-riscv64-unknown-elf picolibc-riscv64-unknown-elf
python3 firmware/wch/check_rv32_core.py --specs picolibc.specs
```

If the compiler cannot find the specs by name, supply its installed full
path (see `dpkg -L picolibc-riscv64-unknown-elf`). With an external embedded GCC
that already provides C headers, `--cc /path/to/compiler --size /path/to/size`
can be used without `--specs`.

The script compiles the existing shared application, the protocol builders,
and the bundled crypto implementation as six RV32 relocatable objects. It
checks each ELF header for 32-bit RISC-V and prints the object sizes; these
are not final flash/RAM requirements. No SDK library, linker script, board
startup, radio driver, or physical device is involved, and no flashable
artifact is produced. WCH interrupt ABI and link compatibility still require
WCH-supported compiler and SDK-example validation.

## Vendor startup and linker qualification

The next separate CI check builds the pinned SDK's unchanged `PWMX_8Bit`
example, not a tracking application. It compiles the startup assembly,
peripheral sources and a small non-network manufacturer example and links
with the original CH592 linker script and ISP library. The ELF is inspected
for the expected architecture and then discarded. No program is exported or
flashed, and no WCH library or compiler is bundled with FindMyHaystack.

The official CH592 example's project configuration calls for WCH GCC12.
CI uses the Linux package from [Community-PIO-CH32V](https://github.com/Community-PIO-CH32V/toolchain-riscv-linux)
at commit `fde267fb356efc11dee4c48ea58a1fd6dc787603`, not a claim that the
package has been supplied directly by WCH. The compiler must pass a compile
check for the WCH fast-interrupt attribute; stock GCC is not substituted,
and the SDK interrupt declarations are not rewritten. For local builds,
use the official [MounRiver Studio toolchain](https://www.mounriver.com/download/)
and the same pinned external SDK checkout:

```sh
python3 firmware/wch/check_vendor_example.py \
  --sdk-root /path/to/ch592 \
  --cc /path/to/riscv-wch-elf-gcc \
  --size /path/to/riscv-wch-elf-size
```

This is a minimal command-line reconstruction of the reference project's
build, not an exact reproduction of all MounRiver IDE flags. It uses the
base RV32IMAC instruction set plus CSR/fence instructions and does not
select optional WCH instruction extensions. It retains the fast interrupt
ABI. Build success is only a compiler/linker interoperability checkpoint;
no device startup, power measurement or network compatibility is implied.

## Experimental TMOS timer driver

`wch_timer.c` implements the first independent WCH task-context service.
It registers a single TMOS task after SDK initialization, checks the vendor
625-microsecond timer unit at compile time, and accepts only whole seconds
within the existing application's 1–60 second timer range. It uses a
periodic SDK task rather than software polling; actual sleep current and
clock accuracy remain unmeasured. Registration and start/stop failures are
returned to the caller. A terminal stop or failure invalidates the callback
and prevents restart during that boot; a delayed event therefore cannot
invoke application work using a new callback. No BLE or power-register
changes are made by this driver.

The host simulator links the actual implementation against mocked TMOS
functions with the pinned SDK declarations. It exercises valid periods,
invalid arguments, duplicate start/registration, message handling, SDK
failures and delayed events after stop. CI also compiles the timer adapter
with WCH GCC12. These checks do not prove actual TMOS timing, handling of
coalesced scheduler events, wake/sleep semantics or return values on hardware.
A physical SDK-initialized CH592 test is required before connecting this
service to `fmh_app_init()` or using it to advertise. Battery readings will
remain unknown until board-specific hardware measurements are validated.

## Experimental DataFlash storage

`wch_journal.c` implements a two-block append-only journal for a scalar
setting, independent of the radio and without assigning it to the application
clock or any credentials. It writes the payload and CRC first, verifies the
readback, and writes the commit marker last. The last committed value is
preserved in the other block during a rollover erase. An unchanged value
skips programming and erasing. Invalid or interrupted records are skipped;
if there is no committed anchor and no erased slot, neither block is erased.
The CRC is for accidental corruption detection, not authentication.

`wch_dataflash.c` is a CH592 SDK adapter. The vendor `ISP592.h` explicitly
requires 4 KiB erases for CH592A; shorter erase lengths can cause a permanent
loop. The adapter only uses two complete aligned erase blocks, checks the
32 KiB DataFlash bounds, and excludes **whole erase blocks** overlapping the
SDK-configured BLE SNV area. It has no default address and opening it performs
no flash operations. A caller must reserve both blocks exclusively and
review other application/bootloader data, the actual SDK configuration,
flash endurance and radio scheduling before use. The vendor's aligned-RAM
buffer requirement is met using local word arrays. Program and erase results
are checked. Operations run in task context only.

CI exercises 22 simulated interrupted writes, first-record failure, rollover
and interrupted erase, unchanged-value handling, CRC rejection, read errors,
occupied-block protection, range checks and a simulated SDK backend round
trip. The WCH compiler also builds both experimental modules against the
real pinned SDK. No physical DataFlash has been written. The current journal
scans both blocks per load/save; the read overhead, actual programming/erase
behavior, brownout recovery, wake energy and endurance are not measured.
Do not enable it as a production store or choose fixed addresses until the
board's reserved memory map and real interruption tests are verified.
Battery monitoring remains unavailable pending board and ADC calibration.

## Experimental battery measurement (standalone laboratory only)

The pinned CH592 SDK exposes an internal VBAT channel, initialized by
`ADC_InterBATSampInit()` with a -12 dB gain. The ADC is 12-bit. The SDK
also uses the same ADC for internal temperature measurement in its BLE HAL
(`MCU.c`). Its single-conversion and rough-calibration functions wait on
START without a timeout. See the pinned
[ADC implementation](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/SRC/StdPeriphDriver/CH59x_adc.c)
and [BLE HAL](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/HAL/MCU.c).

`wch_battery_lab.c` provides a one-shot raw measurement for an isolated
non-BLE bench harness only. The caller must exclusively own the ADC and
touch-key peripheral, disable the ADC interrupt, configure clocks, and
provide a bounded, experimentally validated settling-delay callback.
The routine rejects an already-powered ADC, active conversions, pending
results, DMA/interrupt enables and active touch-key configurations. It
discards the first conversion, collects five samples, limits each conversion
to 4096 polls (not a calibrated time), and restores the original ADC
channel, gain and powered-down configuration on success and failure.
No timer, continuous conversion, application wiring or battery reporting is
enabled. No safe BLE coexistence is asserted. The simulated register tests
check software paths, not hardware flag semantics or timeout recovery.

`wch_battery.c` independently converts five raw counts into millivolts
using a two-point board-specific calibration, rejects clipping, extrapolation,
unstable readings and invalid calibration, and uses the median to reduce
small fluctuations. The example calibration in the unit test is synthetic,
not a WCH factory transfer function. Do not equate this voltage with cell
voltage if the ADC senses a regulated rail. No state-of-charge curve is
assumed; the actual tracker battery field remains unknown.

### Bench procedure before enabling battery support

1. Establish the exact CH592 variant, power circuit and allowable supply range
   from the board schematic and variant data sheet. Confirm what the internal
   VBAT path measures; use an independent voltmeter at the relevant node.
2. In an isolated harness with no initialized BLE stack, acquire repeat raw
   counts with a stable bench supply at two safe voltage points bracketing the
   intended range, and record the measured voltages. Determine settling time
   and spread threshold empirically. Verify at several intermediate voltages,
   temperatures and on more than one device. Set a documented error limit and
   reject calibration if validation fails. Do not extrapolate or use a
   regulated rail as a cell-voltage reading.
3. Use a current profiler to compare baseline sleep current, ADC wake peak,
   integrated charge per measurement, and current after both success and
   forced failure. Verify that the peripheral actually powers down.
4. Calculate measurement overhead as charge per measurement divided by the
   interval; select a schedule only after measuring the real current and
   availability requirements. Test BLE timing, temperature compensation and
   ADC arbitration separately before enabling any production measurement.

Both modules are host-tested and compiled as relocatable objects by CI; no
SDK-linked measurement image is produced. No current consumption, voltage
accuracy, battery-life improvement or hardware qualification has yet been
measured.

## Sleep and RTC wake-up qualification

The pinned SDK's `CONFIG.h` defaults to `HAL_SLEEP=FALSE`. With
`HAL_SLEEP=TRUE`, `CH59x_BLEInit()` registers `CH59x_LowPower` in the
BLE library's idle callback and `HAL_Init()` initializes RTC wake-up.
The SDK chooses sleep from its absolute RTC deadline and subtracts a
nominal oscillator wake allowance (default 1.6 ms, minimum sleep 1 ms).
It preserves RAM and keeps the vendor's RF/clock calibration active.
Sources: pinned [CONFIG.h](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/HAL/include/CONFIG.h),
[SLEEP.c](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/HAL/SLEEP.c),
[RTC.c](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/HAL/RTC.c)
and [MCU.c](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/HAL/MCU.c).

The new `wch_sleep_plan.c` is an independent, pure RTC timing qualification
helper: it rejects past/ambiguous, excessively distant, too-close and
out-of-domain deadlines; subtracts the wake allowance; and normalizes the
trigger across RTC wrap, including the exact-zero boundary. Its horizon
must be shorter than half the counter cycle; it cannot distinguish multiple
full wraps. Too-short sleep can be rejected without changing the radio
schedule. The current lab contract uses a 60-second horizon and vendor
nominal guard/minimum; **neither sets the actual BLE sleep interval** nor
constitutes a measured safe margin. The planner does not power down the
chip, replace the vendor callback, or change any production settings.
Validated sleep windows must be recomputed atomically against the stack's
earliest deadline before use; a stale plan is not permission to sleep.

CI tests all 961 start/deadline pairs in a synthetic 31-tick domain plus
real-size CH592 counter rollover, exact-zero wake target, invalid parameters
and integer boundary cases. WCH GCC compiles the helper, configuration
contract, and unchanged vendor HAL SLEEP/RTC/MCU and power source modules
with sleep enabled for both internal 32 kHz and external 32.768 kHz clock
profiles. Symbol checks confirm the vendor idle-callback and RTC wake paths
are present. No BLE stack is linked or run, firmware image exported, or SDK
file modified. The external-crystal profile requires a suitable physical
board. DCDC is left disabled; temperature/RF and periodic calibrations
remain enabled. Do not select either board clock or adjust the wake allowance
without measurements.

### Hardware qualification and blockers

- The vendor code calculates a wraparound wake trigger with an inclusive
  comparison at the wake allowance boundary. The exact boundary can yield
  an absolute trigger equal to the configured RTC count limit. Confirm the
  actual hardware counter/trigger semantics before deciding whether the
  vendor path needs correction; the pure helper uses an exclusive modulus.
- The vendor sleep routine waits for the RTC to advance after waking, and
  the underlying power function uses wait-for-interrupt and a recovery path.
  CI cannot establish wake-up liveness or behavior when the RTC stalls.
  A lab recovery strategy and instrumented fault tests are required.
- Do not use manual shutdown, RAM power gating, clock gating, or DCDC
  changes around the BLE controller. Confirm regulator/inductor design,
  brownout behavior and stack RAM retention before any changes. Vendor
  sleep also touches battery-monitoring hardware: validate this separately
  from the standalone ADC interface.
- Establish baseline (SDK sleep disabled) and candidate (SDK sleep enabled)
  on the same board, supply, radio workload, clock profile and temperature.
  Record deep-sleep floor, active current, wake charge, wake latency and
  missed/late application events. Use an external current profiler and a
  timing reference; remove UART logging and LEDs from power measurements.
  Exercise short intervals, RTC wrap, pending deadlines, reset recovery,
  temperature drift and supply variation. Measure discovery and owner/safety
  behavior under the same test conditions before enabling production sleep.
- Capture charge per wake and net average current over a representative
  run. The theoretical benefit depends on sleep duration, wake overhead,
  board leakage and calibration activity. No current figure, life extension,
  or hardware validation has been established.

## BLE laboratory lifecycle qualification (non-location, offline)

The vendor Broadcaster initializes BLE, HAL and the broadcaster role, then
runs the TMOS task scheduler. Role startup and advertising changes are
asynchronous. Command acceptance is not evidence that the controller has
started or stopped advertising. See the pinned
[example](https://github.com/openwch/ch592/tree/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/Broadcaster)
and [BLE declarations](https://github.com/openwch/ch592/blob/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE/LIB/CH59xBLE_LIB.h).

`wch_ble_lab_state.c` models a single serialized lab session: wait for
role readiness, request start, verify start, request stop, verify stop.
A synchronous failure, timeout or inconsistent observation enters a terminal
fault state; no restart is supported within that session. An apparent
successful stop is invalidated on late evidence of activity or an SDK
failure. A terminal fault represents an unknown radio state, not an
assertion that RF is off. A real harness must impose independent timeouts,
provide a hardware shutdown/reset mechanism and confirm RF behavior with an
independent scanner. This pure module issues no requests and has no RF
implementation, automatic retries, address manipulation, credentials,
location payloads, or network integration.

`wch_ble_role_observation.c` classifies only the pinned SDK's plain
advertising-role states. Unknown/error/extended flag combinations are
rejected. The SDK's WAITING state explicitly permits a later resumption of
advertising; neither it nor STARTED proves that a stop command completed.
Consequently the observation module does not automatically advance the
state machine. Unit tests check the full state/event matrix, invalid
events/states, normal and terminal paths, and vendor observation values
including all upper-flag combinations below 4096. CI also compiles both
modules with WCH GCC12.

### Remaining BLE release gates

- The existing application HAL uses synchronous void-returning functions,
  whereas the WCH role startup and advertising updates can be asynchronous.
  Do not simply substitute the WCH API for that HAL. A future adapter must
  represent operation acceptance, observed completion and errors separately.
- The role notification contains no request identifier; direct advertising
  data update uses a separate completion message. The pinned header does not
  establish a buffer-copy or wrapper-completion contract. Avoid mixing
  wrapper and direct GAP calls or retrying ambiguous timed-out operations.
- Any physical diagnostic must use only a fixed, neutral, non-location
  payload and the board's normal identity in an isolated lab on owned
  hardware. Verify first initialization, command rejection, unexpected
  notifications, actual RF start and shutdown, and owner-controlled reset.
  No Apple/Google network identifiers or keys are used in this exercise.
- Independently verify owner control, disabling and unwanted-tracker safety
  behavior (including alerts and audible/visible safeguards as applicable)
  before any production integration. The current synchronous interfaces and
  laboratory tests do not establish that these protections are implemented
  or preserved on CH592. Do not remove or relax them to save power.
- Qualify board and SDK timing with sleep and calibration intact; all
  distribution and license checkpoints still apply. No flashable WCH
  application, network compatibility or measured power improvement is
  implied by these tests.

### Unchanged vendor Broadcaster compile gate

The external, pinned SDK's three unmodified application/profile translation
units are compiled and partially linked into a relocatable object.
`check_ble_example.py` verifies RV32 ELF object type, expected six
unresolved API references and corresponding exported symbols in the
vendor's existing BLE archive. It does not link that proprietary archive
into an executable, demonstrate ABI/runtime compatibility, generate a
flashable image, or run the vendor example. Temporary outputs are deleted.
Use the same pinned WCH compiler as the other gates:

```sh
python3 firmware/wch/check_ble_example.py --sdk-root /path/to/ch592 \
  --cc /path/to/riscv-wch-elf-gcc --size /path/to/riscv-wch-elf-size \
  --nm /path/to/riscv-wch-elf-nm
```

## CH582 candidate: separate CH58x family declaration check

CH582 is not interchangeable with CH592. A separate external
[openwch/ch583 SDK snapshot](https://github.com/openwch/ch583/tree/bd508ad7ceed48377619837051412a651952857f)
is pinned to commit `bd508ad7ceed48377619837051412a651952857f`.
The vendor repository is labeled CH583, so the CH58x family declaration
check does not itself establish support for every CH582 silicon variant.
The probe verifies the exact header Git blob
`e28e94c55be6297be4872aae65b0e76d883a25a5`, timer units, message/event
widths, scheduler declarations and plain BLE role-state declarations.
The header was retrieved from the pinned SDK and the probe passed locally
using GCC syntax-only compilation.

```sh
git clone https://github.com/openwch/ch583.git /path/to/ch583
git -C /path/to/ch583 checkout bd508ad7ceed48377619837051412a651952857f
python3 firmware/wch/check_ch582_sdk.py --sdk-root /path/to/ch583
```

A separate CI workflow checks the pinned external SDK and rejects modified
headers. No WCH SDK code is copied into this repository, no functions are
called, and no library is linked. Next gates are exact CH582 silicon and
board selection, manufacturer-confirmed SDK compatibility and toolchain,
unchanged non-radio example compile/link, and laboratory confirmation of
clock, flash, ADC, power and owner/safety behavior. Do not copy the CH592
DataFlash geometry, power registers or linker map to CH582 by assumption.
No production target, measured current or compatibility is established.

## CH592 non-radio integrated lab

The laboratory entry point `ch592_lab_main.c` exercises the battery
calibration and RTC sleep planning functions with synthetic inputs. Host
CI executes the self-test, while `check_lab_example.py` links the same
entry point against pinned vendor startup code and checks the resulting
ELF and memory bounds. It does not initialize BLE, read a real ADC,
enter sleep, write flash or produce a distributed image. No power
or hardware behavior is established by these checks.

Use the same pinned SDK and compiler as the vendor GPIO example:

```sh
python3 firmware/wch/check_lab_example.py --sdk-root /path/to/ch592 \
  --cc /path/to/riscv-wch-elf-gcc --size /path/to/riscv-wch-elf-size \
  --nm /path/to/riscv-wch-elf-nm
```

The synthetic CH592 lab additionally checks the portable power resource
guard for acquisition, fault on unconfirmed cleanup, and explicit
recovery. The result uses failure-mask bit 6. This is a mock scenario,
not actual ADC operation or deep-sleep qualification.

## Opt-in neutral BLE SDK diagnostic

`wch_ble_lab_diagnostic.c` uses the pinned SDK broadcaster and TMOS
interfaces, guarded by `FMH_CH592_NEUTRAL_BLE_LAB=1`. Its fixed
`BLE-LAB` payload is not a location-network advertisement. It requires
an exclusive initialized lab harness, local physical owner initiation
and a separate physical stop/cutoff control; there is no firmware main or
automatic startup. A software timer bounds the diagnostic session and
the state tracks stop confirmation and uncertain failures. Physical RF
shutdown and power draw must be verified externally. CI executes host
SDK mocks and compiles a separate WCH object; no tracker is linked.

## CH58x family PWM build gate

The pinned openwch/ch583 SDK selection guide documents CH582M and CH582F,
but the unchanged PWM example uses CH583 startup and its own linker and
pins. The new `ch58x_vendor_example.py` checks the pinned manufacturer
source and builds an ephemeral CH583 PWM ELF with the WCH compiler.
It provides family-level build evidence only, not CH582 board compatibility,
functional or power results. No target execution or binaries are exported.

The opt-in CH592 ADC diagnostic wraps the existing battery calibration and
lab read routines and performs a one-shot measurement under an explicit
local owner initiation contract. See `ch592_adc_diagnostic.md` for board,
supply, timing, verification and isolated build requirements. The host mocks
and SDK object check do not verify real electrical behavior.
