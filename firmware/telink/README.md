# Telink TLSR825x (B85) qualification notes

**Status: source/documentation reviewed; uncompiled, unflashed, unsupported.**
This is a plan for a standalone non-location hardware diagnostic, not firmware
for an Apple or Google location network. No SDK code, archives, toolchain,
firmware image or protocol-specific implementation is included.

## Verified SDK snapshots

Telink identifies the TLSR825x as B85, a TC32-core device family. Do not select
the RISC-V `tl_platform_sdk` or reuse the CH592 RISC-V compiler. The vendor
release notes require the TC32 ELF GCC 4.3 toolchain; Telink IoT Studio or its
VS Code extension provide the documented development environment.

| Purpose | Repository and inspected revision | Release / board |
|---|---|---|
| Initial, non-radio driver qualification | [tc_platform_sdk](https://github.com/telink-semi/tc_platform_sdk/tree/560fb334878028136150abfa3738a5af682349a7) | V3.6.1; B85 EVK C1T139A30_V1_2 |
| Later generic BLE stack qualification | [tc_ble_sdk](https://github.com/telink-semi/tc_ble_sdk/tree/94f7414739dd43a588e7f54af59048ef29d6abb8) | V4.0.2.5(PR); B85 EVKs C1T139A30_V1_2 and C1T139A3_V2_0 |

The second release identifies its platform baseline as V3.5.2. Treat these
as **separate SDK snapshots**, not interchangeable sets of headers or binary
libraries. The release-note version is an observed vendor statement, not an
independent test or recommendation to ship a pre-release.

## Source and build entry points

The pinned platform SDK contains an unchanged, non-BLE GPIO demonstration and
a board-specific build target:

- [B85_Driver_Demo_cmake.json](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/cmake_configs/B85_Driver_Demo_cmake.json):
  inspect the `GPIO_Demo` target. It specifies `MCU_CORE_B85=1`, GNU C99,
  TC32-GCC, packed structures and short enums/wchar, startup assembly, the
  `project/tlsr_tc32/B85/boot.link` linker script and the `driver` library.
  These options define the vendor ABI; a host GCC build cannot qualify it.
- [GPIO_Demo/main.c](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/demo/vendor/GPIO_Demo/main.c)
  and [GPIO_Demo/app.c](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/demo/vendor/GPIO_Demo/app.c):
  unmodified platform initialization and test application.
- [Platform release notes](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/doc/tc_platform_sdk_Release_Note.md)
  and [vendor setup guide](https://doc.telink-semi.cn/doc/en/software/res/sdk/driver/getting_started/platform_sdk_get_started_en/).

For eventual peripheral abstraction, the *separate* BLE SDK snapshot has
inspected B85 declarations in
[stimer.h](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/tc_ble_sdk/drivers/B85/stimer.h),
[adc.h](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/tc_ble_sdk/drivers/B85/adc.h),
[pm.h](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/tc_ble_sdk/drivers/B85/lib/include/pm.h)
and its [B85 linker script](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/tc_ble_sdk/build/B85/boot.link).
These establish that relevant timer, battery ADC and sleep interfaces exist;
their timing, safe operating conditions and retention semantics are not yet
verified by execution. See the [BLE release notes](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/doc/tc_ble_sdk_Release_Note.md)
and [getting-started documentation](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/doc/tc_ble_sdk_get_started_en.md).

## Qualification sequence

1. Obtain the vendor toolchain and check its version, provenance, download
   integrity and terms. Pin exact compiler and source revisions. Do not
   silently substitute a GCC for another architecture.
2. Build the unchanged platform GPIO example using its vendor target;
   record flags, compiler identity and section sizes. Initially restrict
   automated testing to object/ELF build validation, with no distributed binary.
3. On an identified B85 board with its own supported debugger/programmer,
   verify boot, GPIO and clock behavior. Vendor documentation recommends
   Programmer V3/BDT; do not assume an existing ARM SWD probe is suitable.
4. Qualify timer rollover, reset handling, storage bounds and voltage-aware
   flash protection, then validate ADC readings against calibrated bench
   measurements. Check flash size and retention RAM for the exact chip and
   linker layout; never infer these from a module seller's generic B85 label.
5. Measure sleep/wake behavior, active and idle current, retention integrity
   and wake latency using a current profiler, fixed conditions and repeated
   runs. Maintain vendor calibration, power and flash safeguards; no inferred
   battery-life claims are justified.
6. Only after these gates, consider isolated generic BLE diagnostics on owned
   equipment with a neutral non-location payload, independent RF verification
   and documented owner shutdown. Network compatibility, unwanted-tracker
   detection and privacy/safety compliance require independent qualification.

## Licensing and limits

Both official README files declare Apache-2.0 for their projects. The BLE
SDK also provides a [per-file license list](https://github.com/telink-semi/tc_ble_sdk/blob/94f7414739dd43a588e7f54af59048ef29d6abb8/license_list.txt).
That list contains Apache-marked source files but does not establish licensing
for every compiled archive or external tool. Review the exact SDK files,
binary-library terms, toolchain redistribution terms and compatibility with
this project's license before distributing a combined firmware. Keep SDKs
external to this repository in the meantime. No TC32 toolchain was available
in the current environment, and no actual B85 build or hardware test has run.

The official sources do not establish this project's compatibility with
either location network, current component costs or achieved energy savings.

## Reproducible compiler qualification

The manufacturer now publishes a Linux TC32 development container in
[GitHub Packages](https://github.com/orgs/telink-semi/packages/container/telink-dev-tc32/768243833?tag=1.0.0),
also referenced by its [official VS Code extension documentation](https://doc.telink-semi.cn/doc/en/software/res/tools/vscode_ext/telink_vscode_ext_ug_en/#telink-docker-usage).
The reviewed version 1.0.0 has immutable digest
`sha256:b624c09e880cfc39d8d034062097b6bfeecab91c816fcc32fccd611eafe8d85a`.
The new separate CI gate uses that digest rather than a mutable tag.

`check_sdk.py` validates the Git revision, input hashes, clean checkout,
B85 target configuration and required build directories before using any
compiler. `check_gpio_example.py` then checks the compiler version, the exact
vendor C options and two untouched GPIO application translation units. It
requires little-endian relocatable TC32 ELF objects, verified using the
matching objdump; it never links the proprietary driver library, executes
the vendor post-build steps or exports an image.

CI runs the independently pinned SDK and compiler image with read-only
mounts, networking disabled during compilation, no device access or
credentials, no extra Linux capabilities, and temporary output. There is
no cache or artifact publication of the compiler, SDK or resulting objects.
The manufacturer publishes the container, but the individual compiler and
library redistribution terms still require review.

A locally authorized compiler installation may also be used:

```sh
python3 firmware/telink/check_sdk.py --sdk-root /path/to/tc_platform_sdk
python3 firmware/telink/check_gpio_example.py --sdk-root /path/to/tc_platform_sdk \
  --cc /path/to/tc32-elf-gcc
```

A passing compile gate will qualify only those two C translation units.
Startup assembly, linking, runtime, power and physical board behavior remain
independent qualification steps. This is not a flashable Telink firmware.

The published container does not contain Python 3; CI performs Python/Git
metadata checks on the host and calls the equivalent Bash compile-only
probe `compile_gpio_container.sh` inside the isolated container. Local use
of the Python compile script remains supported.

**Toolchain version discrepancy:** The pinned official image actually reports
`4.5.1.tc32-elf-1.5` from `tc32-elf-gcc -dumpversion`, not the GCC 4.3
series specified by the platform SDK release notes. The CI container probe
now requires this exact observed version and qualifies it as a separate
compiler candidate. A successful test is preliminary compatibility evidence
only, not evidence that the SDK vendor recommends 4.5.1. The local Python
probe retains the documented GCC 4.3 requirement.

## Full vendor GPIO link qualification

The build gate additionally reconstructs the pinned GPIO example from its
42 original C/assembly translation units, preserving its documented
compiler options, startup mode, original linker script and driver library.
It checks the TC32 executable format, zero entry address, representative
sections and unresolved symbols. A disposable ELF and linker map are used
only inside the offline container and deleted afterwards; no image is
extracted or distributed, and no devices are connected.

`check_link_report.py` independently validates the selected flash-mode
startup, vector/ramcode alignment, retention and static SRAM placement
against the pinned script's assertions. Only selected linker symbols and
size information leave the container. See [LINKER_NOTES.md](LINKER_NOTES.md)
for interpretation and limitations. These checks do not qualify physical
RAM/flash limits for an arbitrary TLSR825x module, startup execution or
power behavior. The compiler version discrepancy and licensing constraints
above still apply.

## First read-only hardware adapter

`b85_clock.c` reads the pinned B85 SDK's 16 MHz system timer via
`clock_time()`. `b85_clock_math.c` converts whole milliseconds to ticks
with an explicit half-wrap bound, avoiding overflow. The independent
`firmware/platform/tick_deadline.c` provides a one-shot, wrap-aware timer
for continuously running modulo-32-bit counters; the caller must invalidate
it if sleep/reset/clock reconfiguration can interrupt that clock. This is
not an application RTC, BLE scheduler or physical wake timer. No register
writes or radio operations are performed by the adapter. Host tests check
conversion and wrap/expiry behavior; TC32 CI compiles all three modules
against the pinned platform SDK. Hardware timing and continuity during
sleep still require measurement.

## Stock vendor PM_Demo compilation

The CI gate verifies the pinned B85 vendor PM_Demo project metadata,
source hashes and unmodified default 32 kHz RC wake-up suspend profile.
It then compiles the vendor main and application translation units and
checks the TC32 ELF objects and SDK power-management symbol references.
This is compile-only qualification; no PM demo is linked, run or exported.
It does not establish wake-up reliability, retained RAM or current draw.
