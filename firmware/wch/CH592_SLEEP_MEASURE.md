# One-shot CH592 sleep-current comparison (non-radio)

Two laboratory entry points share exactly one source: variant 0 waits awake
for a local GPIO event, variant 1 invokes the pinned manufacturer's sleep
routine once with the retention configuration of the non-radio PM example.
Neither initializes Bluetooth, transmits, writes credentials or changes the
existing tracker build. They are static CI link checks, not release binaries.

The SDK's PM example uses PA5 active-low. First verify that this input is
actually available on the specific board and that its reference circuit is
appropriate. Use a regulated, current-limited supply and accessible independent
power cutoff. No board other than the verified reference wiring is assumed.
The fixture does not configure other pins or enable DCDC. The manufacturer's
sleep function disables its voltage monitor internally; do not use this bench
with a battery that relies on that monitor or as deployed firmware.

For a supervised A/B experiment after hardware review, use the same physical
board, supply, meter configuration, temperature, button circuit and fixed
window. A fresh local press/release arms the one-shot test; a subsequent
press supplies the wake event. Status 1 means waiting; 2 means approaching
the observation window; 3 means the GPIO ISR ran and the RAM probe survived;
4 means the software did not observe both. These values are not proof of
sleep entry, wake latency, or full retention. The start/wake timing can race
and an unexpected interrupt can return from sleep; discard runs without a
verified low-current plateau and clearly observed wake. No automatic reentry,
no delayed autonomous operation. Reset manually between independent repeats.
Exclude button transition, boot, debugger attach and post-wake busy loop from
steady-state windows; record those separately if measured. Debugger and
board power circuitry may materially affect observations. Do not treat the
active variant as an operational tracker baseline.

Use at least three independently recorded equal-duration windows for each
variant and analyze them using the existing
`firmware/tools/compare_energy_profiles.py`. Observe actual sample bandwidth
and instrument uncertainty. The resulting comparison is a non-radio
board measurement only, not battery life, a radio workload, or a validated
power optimization for any network. Real measurements and physical wake
verification are still outstanding.

## CH58x family reference qualification

The same fixture also has a separately selected `ch583-reference` profile
using the pinned openwch/ch583 SDK (bd508ad7ceed48377619837051412a651952857f).
Its linker reserves 32 KiB SRAM, and its stock PM example uses
`RB_PWR_RAM30K | RB_PWR_RAM2K`, not the CH592 retention mask. The compiler
uses the actual CH583 startup and ISP archive, and the ELF verifier checks
the matching SDK memory geometry, not an assumed CH582 memory size.
Both profiles require an explicit selection. The SDK's sleep procedure
has its own wake logic; an external cutoff remains required.

This is evidence for the CH583 family reference build only. Do not select
that profile for a CH582 board until its exact part, package, startup,
retention configuration and linker map are independently verified. No
claim is made that a CH582 has the same physical capacity, that either
fixture works on a board, or that either can be distributed as a tracker.
