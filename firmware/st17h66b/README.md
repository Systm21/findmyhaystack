# ST17H66B: qualification of the hardware target

Status: **research / vendor SDK blocked (not a firmware build target)**.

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
