# CH592 integrated neutral BLE bench build

This is a complete SDK-linked bench application, not the Find My/Find Hub
application. It uses only the existing fixed non-location BLE-LAB diagnostic.
No location payload, provisioning, key storage, or automatic transmission.

The new entry point initializes the reference-board button input pins and
waits for a stable release followed by a stable new local press before
initializing the vendor BLE stack. Stop takes priority when sampled,
including when both buttons are pressed; no second start is possible during
the same boot. The external cutoff is mandatory because neither software
button sampling nor an SDK callback proves that the RF hardware is off.

## Required hardware checks before running

Use only a verified CH592 board with the pinned SDK reference button wiring
(KEY1 and KEY2 active-low, both actually present and wired to their respective
GPIOs), safe supply, verified clock startup and independently accessible
physical supply cutoff. Do not assume a generic CH592 module or a different
package exposes both GPIOs. The reference wiring must match the schematic;
do not connect or drive arbitrary pins. Test disconnected and stuck keys
and exercise the physical cutoff before any RF diagnostic. The nominal
10 ms sampling interval and ten-sample input gate are not a calibrated
hardware safety or watchdog timer. The firmware remains a bench diagnostic.

The build uses normal vendor identity and default clock calibration,
without the vendor broadcaster application or persistence callbacks.
Deep sleep is intentionally disabled for the input-control test. A linked
binary does not establish hardware or RF behavior. The debug status word
records logical state only; it is not a physical RF detector. No power
savings, range, network recognition or battery runtime follow from CI.

CI uses the existing pinned WCH SDK and toolchain, includes the actual
vendor startup, linker, BLE archive and HAL, and checks the temporary ELF.
Host tests exercise the local physical-input gate. No programming device
is invoked, no SDK source is copied into this repository and no executable
artifact is uploaded. Board-level validation and authorized network SDKs
with unwanted-tracking protections remain separate prerequisites for a
supported tracker firmware.
