# ST17H66B: qualification of the hardware target

Status: **ST17H66 family GCC example under qualification; exact ST17H66B SDK and board still unverified**.

This is a chip-specific qualification record, not a working port or a claim that the
hardware participates in either Apple or Google finding networks.

## Verified evidence and its limits

- Manufacturer: Shenzhen Lenze Technology (Lenze), **not STMicroelectronics**.
  The manufacturer development-document index lists an ST17H66 family datasheet;
  check the latest revision and obtain the exact ST17H66B order-code mapping.
- The manufacturer's ST17H66 family announcement says Bluetooth LE 5.2, 256 KiB
  flash, 96 KiB ROM and 64 KiB SRAM, with the BLE stack in ROM. A different
  manufacturer announcement says 512 KiB flash. Do not select a linker script from
  either announcement alone: the family is sold in multiple variants.
- A distributor identifies the exact **ST17H66B** as Cortex-M0, BLE 5.2,
  TSSOP16 with 256 KiB flash. This is a useful procurement lead, **not an
  authoritative memory map, silicon identification, order-code proof or SDK**.
  The distributor separately lists an OTP-only ST17H66T; it is not a substitute.
- Lenze's family qualification announcement is not proof of finding-network
  certification or compatibility.
- No publicly documented, downloadable SDK/board support package with explicit
  ST17H66B support and redistribution terms could be verified. No verified current
  price, authorised stock, development kit, or part substitution is available from
  these sources. No current consumption or hardware functionality was measured.

## Required inputs before implementation

1. Obtain the manufacturer's exact B ordering-code table, pinout, power/clock
   specification, memory map, bootloader/programming documentation, silicon
   revision/errata, and supported board schematic. Confirm markings on a sample.
2. Obtain an officially licensed SDK for that exact part and revision. Establish the
   compiler version/ABI, linker script, startup, programming tool/debug connection,
   image format, ROM interfaces, and what SDK source/binary material may be
   redistributed. Do not commit proprietary SDK code or binaries without permission.
3. Build and flash an independent vendor GPIO or timer example; check reset,
   watchdog, low-frequency clock and timer wake-up behavior. Verify pin voltage and
   actual retained state using the vendor's documented power APIs and hardware.
4. Implement only documented target-agnostic services with supported SDK APIs:
   monotonic time with wrap handling; bounded sleep and wakeup; retained state
   validated against cold boot/reset; battery voltage when the board provides an
   appropriate ADC path; explicit error reporting for unsupported hardware services.
   The Nordic SDK and its SoftDevice API do not provide a portable Lenze binary or
   register map.
5. Establish a repeatable current-measurement setup. Measure active, idle, sleep,
   transition charges and reset/start-up with a current profiler, initially without
   debugger/UART attached. Report board revision, firmware hash, supply voltage,
   regulator and clock configuration, sample rate, measurement duration and
   distribution. Compare the energy averaged over a representative duty cycle
   against datasheet conditions, not against a different chip's peak specifications.
6. Gate any future radio work on vendor SDK capability/approval and applicable
   network certification, privacy requirements and consent. Chip-level BLE version
   is not evidence of network interoperability or detection probability.

## Acceptance / non-goals

Until the exact SDK, license, reference board and test hardware are in hand,
do not add this target to the supported firmware list or CI build matrix as
a buildable board. Do not manufacture a fake HAL, hard-code a guessed linker map,
write undocumented peripheral registers, or advertise battery-life claims as
measured values. Use ST17H66B as a conditional engineering candidate only.

## Sources (checked 2026-12-18)

Primary manufacturer material, family-level unless otherwise indicated:

- Development documentation: <https://www.lenzetech.com/developDoc>
- ST17H66 family announcement (256 KiB flash, ROM, SRAM, BLE):
  <https://lenzetech.com/news/20210924111452293>
- Earlier ST17H66 family announcement (512 KiB flash variant):
  <https://lenzetech.com/news/20210201100251400>
- Manufacturer package/variant commentary:
  <https://www.lenzetech.com/news/20210308135630274>
- Manufacturer BLE qualification commentary:
  <https://lenzetech.com/news/20210409095529595>

Secondary distributor / mirrored material; do not treat as sole authority for design:

- Distributor's exact B and T part listings:
  <https://www.sramsun.com/list-818-1.html>
- Manufacturer-authored older family datasheet mirrored by device.report:
  <https://device.report/m/03491725473879d8fd7aec47ddb3bc580535fba01a1649b671a1914d3a8bd4b8.pdf>

## SDK and hardware sourcing follow-up (2026-12-18)

The manufacturer's additional document portal is a real public lead:
<https://doc.lenze.club/>. It identifies itself as Lenze's 17Hxx development
documentation repository. Its public crawler-visible index does not enumerate
downloadable SDK archives. A manufacturer-authored family ADC application note
is separately indexed and readable:
<https://doc.lenze.club/public/store/17H6X%28Flash%29/%E3%80%9006%E3%80%91%E5%BC%80%E5%8F%91%E6%96%87%E6%A1%A3/ST17H65_66_ADC_Application_Note.pdf>.
This confirms that family-level developer documentation exists. It does **not**
establish exact B silicon support, an approved compiler version, the full SDK
artifact, or redistribution rights.

The manufacturer's current family product page:
<https://www.lenzetech.com/stProduct/ST17H66> includes reference materials,
file-download and development-kit sections but did not expose an exact ST17H66B
kit identifier, SDK version, download archive or license in the retrievable
content. Its development-document index lists ST17H66 Datasheet v1.5
(2026-08-20), without an exact B SDK row. The document portal is a stronger
next contact point than an independently repackaged vendor SDK.

A third-party discussion from 2022 mentions archive names `ST17H66_SDK` and
`BLE5_ST17H66`. These names are search leads, not verified or vetted packages;
we do not use them as firmware dependencies. The separate community LED
example described below is evaluated externally only. The copyright on a vendor application note alone does not grant
permission to copy the SDK into this repository.

### Procurement leads

A Dutch retailer lists a generic ST17H66 USB-C development board
(HE1074-615), advertised at EUR 13.95 with 7 units in stock in the search
index's October 2026 crawl:
<https://www.hobbyelectronica.nl/en/product/st17h66-development-bord/>.
This is an indicative retailer listing, not a confirmed current inventory,
shipment quote, vendor-approved board, or identification of the fitted B SKU.
Ask the retailer to confirm package markings, exact B silicon revision,
schematic, USB programming bridge, and whether a bare board without a USB bridge
can be used for power profiling. Re-check live price and stock before purchasing.
The chip distributor lists the B SKU, but no independently confirmed quantity,
unit price or training kit. There is also a third-party board-design project
at <https://oshwhub.com/ttyounger/h66>; not adopted or verified here.

### Reproducible, code-free SDK acceptance gate

Do not pretend that the generic Cortex-M0 architecture selects a working
compiler, ABI or application layout. No Arm compiler was found in the local
environment (`arm-none-eabi-gcc` and `clang` were not on PATH at the
time of investigation), and even an available compiler would not prove
Lenze SDK compatibility. We therefore do not create an executable build
gate tied to a guessed toolchain. Once the manufacturer supplies a compatible
SDK, require and record the following evidence **before enabling CI**:

| Gate | Required evidence/result |
|---|---|
| SDK origin | Vendor distribution URL or vendor ticket, exact release, SHA-256 of archive |
| License | Terms for local compilation, publishing derived original source and distributable output; separate permission for any vendor binary/source redistribution |
| Target | Vendor-supported ST17H66B silicon/package/revision, board and programming documentation |
| Build | SDK-documented host OS, compiler and exact version; exact example build command and linker/memory map supplied by vendor |
| Test | Clean local build of vendor non-RF GPIO/timer example, ELF/map artifacts and reproducible clean build log |
| Flash | Vendor-documented flashing route on identified development hardware; verification after power cycle |
| Runtime | GPIO behavior, timer cadence and documented wake behavior; no use of undocumented ROM or peripheral interfaces |
| Consumption | Raw measurement trace for independent non-RF active/sleep/wake states with debug bridge and board parasitics accounted for |

Keep the SDK outside the repository unless its license explicitly permits
redistribution. Pin the verified archive hash in a future locally supplied build
manifest. Only after these checks should CI add a real target with a documented
toolchain and an unambiguous supported board name. Failed or missing checks must
remain a hard block, not a passing host-mock build.


## Community GCC reference (independent of vendor SDK acceptance)

The user supplied [issue #5](https://github.com/biemster/FindMy/issues/5).
Its subsequent January 2023 comment reports a working GCC LED example.
The repository was inspected and the exact source revisions recorded:

| Repository | Pinned commit | Status |
|---|---|---|
| [ST17H66_SDK](https://github.com/biemster/ST17H66_SDK) | `019b881e43da6730ea24977fd6c8a20532f36763` | SDK tree exists; B support and redistribution unclear |
| [BLE5_ST17H66](https://github.com/biemster/BLE5_ST17H66) | `6a068c71cae76379b1e93b4a76b3d0401d03b6b1` | SDK 3.0.9 tree; Keil-oriented |
| [ble-st17h66_fw_power_consumption](https://github.com/biemster/ble-st17h66_fw_power_consumption) | `ace5ceed5faa3f29f09e9bdf82958825d57c3a47` | Example application, not measured current evidence |
| [st17h66_blinky](https://github.com/biemster/st17h66_blinky) | `00a3a7d29815ff98f797ec6ed643e9563ac196e6` | Non-radio LED / timer / sleep example, GCC source |
| [CMSIS_5](https://github.com/ARM-software/CMSIS_5) | `2b7495b8535bdcb306dac29b9ded4cfb679d7e5c` | Pinned CMSIS 5.9.0 headers |

The new CI gate evaluates the referenced LED example as published, without
copying external source, prebuilt binaries or SDK code into our repository.
It verifies the checkout revisions and exact source hashes, compiles and
links with ARM GCC using the example's own specified ABI and linker map,
checks the ELF and deletes temporary output. It does not invoke the external
flasher, run target code, or publish binaries. Public source availability is
not proof of permission to redistribute; confirm licensing before adopting
any SDK code or distributing derived firmware. The example uses fixed ROM
symbols and a community linker map, so successful compilation does not
establish compatibility with an exact B revision or a safe runtime design.
The original vendor acceptance gates above still apply to supported firmware.
