# CH592 neutral BLE diagnostic — compile/mocks only

This module is deliberately excluded from firmware builds. It has no main,
boot hook, hardware-control wiring or tracking-network integration. Compile
requires `FMH_CH592_NEUTRAL_BLE_LAB=1`. Its independent task assumes exclusive
ownership of the GAP broadcaster role, prior SDK/HAL initialization and
continuous TMOS dispatch. Do not mix it with another GAP application.

An independent bench harness would need a local physical owner start control
and explicit `fmh_wch_diag_begin(true)` in serialized task context **only**
after that physical action, a physical cancel control serviced by
`fmh_wch_diag_cancel()` from the same context, and independent physical power
cutoff. The bool is a caller contract only, not hardware-attested consent.
No automatic start or restart is implemented.

The fixed neutral nonconnectable advertisement is named BLE-LAB. No custom
address, credentials, manufacturer or service data are configured. The
five-second one-shot TMOS deadline includes role startup and is armed before
advertising can be enabled. The SDK's limited-discoverability timeout is also
set to five seconds. The TMOS deadline or local cancellation explicitly
requests GAP advertising disable; a separate two-second timer bounds the
software wait for idle confirmation. A late active observation triggers
fault and at most one additional disable submission. The task prioritizes
deadline over start when their events occur together.

Important: SDK parameters and event timing are only declarations and
software requests. The limited timeout may not be honored in this mode;
TMOS cannot independently stop radio hardware when scheduling stalls.
Even STOPPED means only a role idle notification plus disabled-parameter
readback, not physically verified RF shutdown. FAULT is sticky, and
means radio state unproven. Any missing confirmation, failed API,
scheduler stall or contradictory callback requires independent power
cutoff and external verification. Target execution requires an isolated
owned bench, a scanner/sniffer and physical controls and is not part
of this code or CI.

## Compile-only CI gate

The Python check uses the SDK revision and clean source checks from the
existing pinned vendor broadcaster qualification. It checks the explicit
compile guard, exact expected SDK API references and a relocatable ELF
object, and runs 14 independent host mock scenarios including lateness,
deadline and cancel ordering and disable failures. It does not link an
SDK library, export any firmware file or perform hardware operations.

```sh
python3 firmware/wch/check_neutral_ble_lab.py \
  --sdk-root external-ch592-sdk --cc "$cc" \
  --size "${cc%gcc}size" --nm "${cc%gcc}nm"
```

Source reference: the pinned WCH CH592 SDK
[`d839fa17492cc62d29eef2d2b7e44a6725a23e32`](https://github.com/openwch/ch592/tree/d839fa17492cc62d29eef2d2b7e44a6725a23e32/EVT/EXAM/BLE),
especially the `Broadcaster` example and `LIB/CH59xBLE_LIB.h`. SDK files
remain external and the proprietary BLE archive is not linked.
