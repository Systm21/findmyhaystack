# B85 GPIO demo: startup and linker memory qualification notes

Scope: the vendor's unchanged, non-BLE `GPIO_Demo` at `tc_platform_sdk`
revision `560fb334878028136150abfa3738a5af682349a7`. This is a static
source review for an isolated build qualification, not evidence that a board
boots, that any low-power mode works, or that a firmware port is supported.
Do not flash the qualification output or publish SDK-linked firmware before
hardware, licensing and safety requirements are satisfied.

## Exact SDK inputs

- [`B85_Driver_Demo_cmake.json`](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/cmake_configs/B85_Driver_Demo_cmake.json): the `GPIO_Demo` target selects `-DMCU_STARTUP_FLASH`, `MCU_CORE_B85=1`, the TC32 compiler with the vendor ABI flags, the B85 driver archive, and `boot.link`.
- [`chip/B85/boot/cstartup_flash.S`](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/chip/B85/boot/cstartup_flash.S) (Git blob `d9ef82a29ac925867528ca6a76f13c71026dfcf7`).
- [`project/tlsr_tc32/B85/boot.link`](https://github.com/telink-semi/tc_platform_sdk/blob/560fb334878028136150abfa3738a5af682349a7/project/tlsr_tc32/B85/boot.link) (Git blob `87b95f740ae5a05f4c66227b08b9dfee5412896d`).

The flash startup mode exports absolute selector symbols `__LOAD_FLASH=1`,
`__LOAD_DUT=0`, `__LOAD_RAM=0`. The startup defines SRAM end addresses for
32, 48 and 64 KiB configurations but selects **32 KiB** by default. For
this exact configuration the mapped SRAM interval is
`[0x840000, 0x848000)`. `__SRAM_SIZE` is the exclusive end **address**,
not a length. Do not select a larger startup configuration simply because
a family datasheet lists a larger RAM size. The [manufacturer TLSR825x
part table](https://www.telink-semi.com/products/bluetooth-le/tlsr825x)
illustrates part-specific memory: listed TLSR8258 variants have 64 KB SRAM
and either 512 KB or 1 MB flash; the [TLSR8253 product brief](https://wiki.telink-semi.cn/doc/ds/PB_TLSR8253-E_Product%20Brief%20for%20Telink%20BLE%20SoC%20TLSR8253.pdf)
reports 48 kB SRAM. Confirm the exact model and memory configuration rather
than using a module label or a family maximum.

## Interpreting the link layout

| Symbol or section | Interpretation in this build |
| --- | --- |
| `__start`, `.vectors` | Entry at the start of the linked flash image (address 0); startup branch, exception vectors and boot metadata belong to the vendor's unchanged startup. |
| `.ram_code`, `_ramcode_size_`, `_ramcode_size_align_256_` | The measured extent from address 0 through vectors and RAM code, rounded up to 256 bytes for placement. The raw `.ram_code` section size alone omits the preceding vectors and padding. |
| `.text`, `.rodata`, `_code_size_`, `_rstored_` | Code/constant placement after rounded RAM-code extent; `_code_size_` and `_rstored_` mark the end of the aligned code/constant extent in the flash image. |
| `_ictag_start_`, `_ictag_end_` | The script places a 0x100-byte instruction-cache tag range after the aligned RAM-code extent at the mapped SRAM base. Startup initializes instruction-cache tags. |
| `.retention_data`, `_retention_data_start_`, `_retention_data_end_` | Flash-mode placement starts after the aligned RAM-code extent plus a 0x900-byte instruction-cache/tag budget. Its storage address in the linked image is `_rstored_`; startup initializes it from there except on the retained-wake path. Retained span from SRAM base includes earlier reservations, not just application retention variables. |
| `.my_code` | NOLOAD storage for `.spi_slave_buff` input sections; count any present range against SRAM, not initialized image bytes. |
| `.data`, `_start_data_`, `_end_data_`, `_dstored_` | Initialized SRAM data, copied by startup from its image storage offset `_dstored_`. |
| `.rf_certification_cfg`, `.sdk_version` | Additional initialized output sections with explicitly assigned storage addresses; count actual sizes only if present. No RF operation is implied by these generic SDK section names. |
| `.bss`, `_start_bss_`, `_end_bss_` | NOLOAD zero-initialized RAM, with a default 0x180-byte (384-byte) IRQ stack reserved by the startup in BSS. Inspect the map for the actual allocation; SVC stack starts at the configured SRAM end and is not included in the ordinary BSS count. |
| `_bin_size_` | Vendor linker arithmetic for stored image extent (aligned code/constant extent plus initialized retention, data, certification config and SDK-version sizes). Excludes NOLOAD and stack. This is a linker-derived figure, not a measured physical flash partition. |

Useful image-independent calculations, provided the actual map confirms the
expected section layout:

- Configured SRAM span: 32,768 bytes.
- Linked SRAM span through BSS: `_end_bss_ - 0x840000`. Includes lower
  reserved/cache/RAM-code space and intervening gaps; not interchangeable
  with `.data + .bss` or with live RAM occupancy.
- Distance from BSS end to configured SRAM end:
  `__SRAM_SIZE - _end_bss_`. This is a static gap, not proven free heap or
  worst-case stack capacity. The startup's `irq_stk` allocation is separate
  from the SVC stack margin below.
- Retention span at link time: `_retention_data_end_ - 0x840000`. This is
  **not** a sleep-mode retention measurement or a guarantee of preserved
  state after an actual sleep transition.

The unmodified linker script enforces two strict assertions:

1. `_retention_use_size_div_16_ < 2048`, where the symbol is the ceiling of
   the retention span divided by 16. Thus the permitted static span is at
   most 32,752 bytes. The accompanying comment discusses 16/32 KiB options
   and calls 16 KiB the default, but the executed arithmetic checks against
   32 KiB; use the arithmetic, not the stale comment. A real 16 KiB
   retention selection would require separate evidence and bounds.
2. `_end_bss_ < (__SRAM_SIZE - 600)`. At the SDK-selected end address the
   strict threshold is `0x847da8`; the static gap must exceed 600 bytes.
   It is a nominal stack reserve, not a runtime stack-overflow detector.

There is no `MEMORY` flash-region declaration nor equivalent flash-capacity
assertion in this script. Passing the two assertions therefore does not
establish that a stored image fits the actual board's flash, bootloader,
reserved calibration data or partitions. Never infer an available flash
write region from the code-size symbol or use the entire part's nominal
flash capacity as available application storage.

## Evidence to record and limits

In the isolated qualification build, print the compiler identity, selected
startup and linker assertions, ELF section extents and linker symbols (via
TC32 binutils). A map or the equivalent section/symbol reports should verify
entry, startup mode, selected SRAM end, boundaries, non-overlap and actual
extent of RAM-code and initialized image sections. `PROVIDE` in GNU linker
scripts can leave unreferenced symbols absent from the normal ELF symbol
list: inspect map assignments/sections where appropriate and report absent
symbols rather than inventing values. Also inspect orphan/extra sections,
which might not be represented by simple sums of named sections. Leave
vendor flags and assertions intact. Keep output temporary, with only
non-executable reports/logs retained; no binary export, post-build flashing
or hardware access is needed for this review.

Static reports do not measure interrupt nesting, SVC stack watermark,
heap growth, runtime allocation, exact SRAM retention bank selection,
current draw, low-voltage behavior, startup success or timing. Measure these
independently on owned hardware with identified chip/board, unchanged vendor
safeguards, an independent observer and a separate authorized test plan.
