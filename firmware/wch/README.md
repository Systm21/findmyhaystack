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
