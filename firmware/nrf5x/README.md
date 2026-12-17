## FindMyHaystack firmware for nRF51 and nRF52

Battery-optimised firmware for Nordic nRF5x chips, based on the work of [acalatrava](https://github.com/acalatrava/openhaystack-firmware)
and [Macless Haystack](https://github.com/dchristl/macless-haystack).

The tag can advertise for **Apple Find My** (OpenHaystack keys), for **Google Find Hub** (FMDN) or for **both**.
The easiest way to set it up is [FindMyHaystack Studio](../../studio/README.md) (create keys, flash, add to the app – with a GUI).

| Keys flashed | Behaviour |
|---|---|
| Apple only | Apple advertisement every 5 s (or as set); with several keys the next one every 30 minutes (or as set) |
| Google only, fixed ID | Find Hub advertisement every 2 s (or as set), no timer at all |
| Google only, rolling IDs | as above, plus a new ID every 1024 s computed on the tag |
| Apple + Google | switches network every 10 s; each one is sent every second while it is its turn (or as set) |

**How often the tag sends**, set in the Studio under *Sending and battery* or with `patch_firmware.py`:

| Option | Default | Range | |
|---|---|---|---|
| `--google-interval MS` | 1000 ms with both networks, else 2000 ms | 100–10000 | |
| `--apple-adv-interval MS` (v1.3.0+) | 1000 ms with both networks, else 5000 ms | 100–10000 | not to be confused with `--apple-interval`, see rolling keys |
| `--network-interval SECONDS` (v1.3.0+) | 10 s | 2–60 | with both networks: how long each one is sent before the other. Avoid 5 s: Android phones listen about every 10 s when the screen is off and could hit the silent half each time |

With both networks, the tag sends only one at a time. A Bluetooth scanner therefore shows a burst of advertisements of one
network and then a gap of about 10 seconds. That is normal, whatever intervals you choose; only `--network-interval` changes it.

The Studio also shows an estimated battery life. Roughly, with Apple + Google on an nRF51: about 5½ years on a CR2477 or
15 months on a CR2032 (≈ 16 µA on average).

**Why 1 second?** Google's [specification](https://developers.google.com/nearby/fast-pair/specifications/extensions/fmdn) asks for at least one
advertisement every 2 seconds. With both networks each one is silent half of the time, so 1 second sends as many. Shorter intervals are noticed
sooner by phones that only pass by, and drain the battery. An estimate with the scan times from Android's source code, for a phone that stays in
range with its screen off:

| Interval (both networks, 10 s each) | Noticed within 10 s | within 30 s | CR2032 if both send like this |
|---|---|---|---|
| 200 ms | 50–90 % | 100 % | 4 months |
| 500 ms | 50–70 % | 100 % | 9 months |
| 1 s | 25–45 % | 75–85 % | 15 months |
| 2 s | 10–25 % | 35–60 % | 25 months |

Up to v1.3.0 the default was 200 ms for Google and 2 s for Apple. That came from a problem with missing Google locations that had another cause.
Tags keep what they were flashed with; the Studio also keeps their settings.

**Rolling keys** (firmware v0.2+):

- *Apple*: flash 2–50 keys; the tag switches to the next one every 30 minutes (`--apple-interval` sets other values).
  The app queries all of them.
- *Google*: instead of a fixed ID the tag gets the 32 byte identity key (EIK) of a tag registered with rolling IDs
  (Studio, or `google_setup.py --register NAME --rolling`) and computes the EID itself, exactly like a commercial
  Find Hub tracker (AES-256 + SECP160R1, see `fmdn_eid.c`). It needs a clock: `patch_firmware.py` sets it to the time
  of patching, the tag keeps counting and saves the counter to flash every 30 minutes, so it survives a battery change.
  The endpoint announces the IDs up to 24 hours into the past; if the tag had no power for longer, flash it again.

> [!WARNING]
> Tested target: the cheap nRF51822 iBeacons (QFAA, 256 kB flash, 16 kB RAM) from the
> [iBeacon step-by-step guide](https://github.com/acalatrava/openhaystack-firmware/blob/main/apps/openhaystack-alternative/iBeacon%20StepByStep.md).
> The nRF52810 build is tested with a Holyiot 21011. The nRF52832 build compiles but is untested.

**Which file for which chip?**

| File | Chip |
|---|---|
| `nrf51_firmware.bin` | nRF51822 with 256 kB flash |
| `nrf52810_firmware.bin` | nRF52810 (192 kB flash, 24 kB RAM), e.g. in the Holyiot 21011; by its specification also nRF52805, nRF52811 and nRF52832 |
| `nrf52_firmware.bin` | nRF52832 only, it needs 64 kB of RAM and does not start on an nRF52810 |

### 1. Get the keys

Create the tag in the app (**+ → New tag**, Google switch on for both networks). The app shows the Apple advertisement key
(Base64) and the Google key (40 hex characters) together with the command to run. You can also use a `PREFIX_keyfile`
from `generate_keys.py` for Apple, and `python endpoint/google_setup.py --register NAME` for Google.

### 2. Patch the firmware

Download `nrf51_firmware.bin` (or `nrf52_firmware.bin`) and `patch_firmware.py` from the
[latest release](https://github.com/supaeasy/findmyhaystack/releases). `patch_firmware.py` needs only Python 3 and works on
Windows, macOS and Linux:

```bash
# both networks, keys from the app
python patch_firmware.py nrf nrf51_firmware.bin --apple-key "<Apple key, Base64>" --google <Google key, 40 hex characters>

# Apple only, keyfile from generate_keys.py (up to 50 keys, rotated every 30 minutes)
python patch_firmware.py nrf nrf51_firmware.bin --apple output/ABC123_keyfile

# rolling Google IDs (values from 'google_setup.py --register NAME --rolling'), Apple keys every 15 minutes
python patch_firmware.py nrf nrf51_firmware.bin --apple output/ABC123_keyfile --apple-interval 15 \
    --google-eik <identity key, 64 hex characters> --google-pair-date <pairing date>

# Google only
python patch_firmware.py nrf nrf51_firmware.bin --google <Google key, 40 hex characters>
```

The result is written to `nrf51_firmware_patched.bin` (choose another name with `-o`); the downloaded file stays unchanged,
so you can patch it again for the next tag.

### 3. Flash

With an ST-Link V2 and [OpenOCD](https://openocd.org/) (on Windows e.g. from the
[xPack OpenOCD](https://github.com/xpack-dev-tools/openocd-xpack/releases) release). Wire SWDIO, SWCLK, GND and 3.3 V as
shown in `pinout_beacon_without_case.jpg` or `pinout_waterproof_beacon_with_case.jpg` (for both boards and the Holyiot 21011 there is a
[flashing jig](../../README.md#flashing-jigs), so you do not have to solder), then run in this folder:

```bash
openocd -f openocd.cfg -c "init; halt; nrf5 mass_erase; program nrf51_firmware_patched.bin 0x0 verify; reset; exit"
```

With an ST-Link clone that has old firmware, current OpenOCD versions may refuse the `swd` transport; then use
`-f interface/stlink-hla.cfg -c "transport select hla_swd" -f target/nrf51.cfg` instead of `-f openocd.cfg`.
(The Studio tries both automatically.)

For an nRF52, replace `-f openocd.cfg` with `-f interface/stlink.cfg -c "transport select swd" -f target/nrf52.cfg`. If OpenOCD says
*AP lock engaged*, the chip is read-protected: run `-c "init; nrf52_recover; exit"` first, which erases and unlocks it. The Studio
does both by itself.

`mass_erase` also removes the read protection of factory-programmed nRF51 beacons. The `.bin` already contains the SoftDevice,
so it is written to address 0.

> [!NOTE]
> Remove the programmer and power-cycle the tag if it does not start advertising right away.
> With *nRF Connect* on a phone you should see a device with Apple manufacturer data (`0x004C`) and/or the
> Google service `0xFEAA` (frame type `0x41`), depending on the keys you flashed.

### Build it yourself

```bash
git submodule update --init --recursive
NRF_MODEL=nrf51 make build     # or: make build  (nRF52)
```

You need `arm-none-eabi-gcc` and `mergehex` from the nRF Command Line Tools; the GitHub workflow in
`.github/workflows/build.yaml` shows the exact versions.

The **nRF52810** firmware has its own small build in [`nrf52810`](nrf52810). It uses the same `main.c`, but SoftDevice S112 v7.2.0
from Nordic's [nRF5 SDK 17.1.0](https://www.nordicsemi.com/Products/Development-software/nRF5-SDK), because the older S132 does not
support this chip. It does not need `mergehex`:

```bash
make -C nrf52810 NRF5_SDK=/path/to/nRF5_SDK_17.1.0_ddde560
```

Besides the test on a real tag, it was tested in [Renode](https://renode.io/) with 192 kB of flash and 24 kB of RAM: start, all three advertising channels,
switching between the networks, key changes, rolling Google IDs (compared with the Python reference) and saving the clock to flash.

### Development branch: battery reliability and experimental power build

The voltage estimate on nRF51 is clamped to 0–100%. The ADC is stopped and
disabled after a measurement, and a failed measurement is marked unavailable.
Battery readings are cached across Apple key changes and refreshed at boot and
on the existing daily battery schedule. The linear estimate is not a
chemistry-specific state-of-charge measurement. The standard nRF52 image still does not claim
battery measurement support.

The regular nRF52810 build retains its existing power configuration. An
**experimental**, explicitly selected DC/DC build is available for lab testing
only on boards whose schematic and assembled external DC/DC circuit have been
verified against the Nordic reference design. Chip identity alone does not
prove that the board supports this mode.

```sh
make -C nrf52810 NRF5_SDK=/path/to/nRF5_SDK_17.1.0_ddde560 DCDC=1
```

This uses separate build objects and writes
`compiled/nrf52810_firmware_dcdc.bin`, leaving the standard Studio image
unchanged. Do not select or distribute this variant for an unknown board.
It is not a qualified release or a measured claim of longer battery life.

Before accepting the experimental image, compare the ordinary and experimental
images on the same board at the same supply voltage, transmit power and
existing network settings. Record average current and peak current, verify
operation at low supply voltage, and use only your own test tags. Check that
existing network compatibility and unwanted-tracker protections have not
regressed. Keep the original working image for recovery.

Run the portable battery-model test from the repository root:

```sh
gcc -std=c99 -Wall -Wextra -Werror -pedantic firmware/nrf5x/tests/test_battery_model.c -o /tmp/fmh-battery-test
/tmp/fmh-battery-test
```

The same test is integrated with the Studio Python test suite when GCC is
available. Host tests validate calculation and flags, not actual ADC or
RF behavior. The separate experimental nRF52 implementation below needs hardware validation
and a check of Nordic SAADC errata before it is enabled by default.

### Experimental nRF52810 battery monitor

The separate lab build `BATTERY_MONITOR=1` measures SoC supply voltage through
the internal SAADC. It is only meaningful on a verified direct-battery board:
a regulator may hide the actual cell voltage. It uses a single channel, no
burst/oversampling, bounded waits and a stop/disable sequence. Failed
conversions remain unknown; it does not pretend to measure battery capacity.
The voltage conversion is nominal and needs physical calibration/validation.

```sh
make -C nrf52810 NRF5_SDK=/path/to/nRF5_SDK_17.1.0_ddde560 BATTERY_MONITOR=1
```

The result is `compiled/nrf52810_firmware_battery.bin`. Test the voltage at
several points using a current-limited lab supply and multimeter. Check that
sleep current returns to its baseline after a reading, including across
temperature and relevant chip revisions. The standard image is unchanged.
The DC/DC and battery experiments are deliberately separate to isolate their
effects. CI compiles both and uploads them separately from the Studio/release
firmware. Do not treat either lab image as a qualified release.

Nordic errata 241 and 276 describe elevated SAADC current involving multiple
channels; this experiment uses only one channel. Consult the silicon-specific
errata before approving hardware.

### Portable platform boundary (development)

The application now depends on `fmh_hal.h`, rather than the Nordic SDK.
`nordic_hal.c` owns the existing flash page, legacy SDK timer and battery
provider. The two existing Nordic radio drivers implement the same contract.
The existing keys/config marker layout and advertising schedules are unchanged.

A new port must implement the platform interface and validate the target's
radio stack, sleep and clock behavior, persistent storage, safe battery
measurement (or return unavailable), and SDK redistribution terms. WCH CH592
and Telink TLSR825x are candidate targets only: neither is supported or compiled
by this change. Before enabling a new platform, independently validate its
network compatibility and unwanted-tracker protections on owned test hardware.

The shared application also exposes `fmh_app_init()` and `fmh_app_step()`
via `fmh_app.h`. Build the core with `FMH_EXTERNAL_MAIN` only when a platform
supplies its own entry point and scheduler. Nordic builds retain their original
main-loop order and use the same initialization and timing.

The host simulator links the actual application and protocol builders to a
fake HAL, then patches synthetic fixtures into the executable using the
existing patcher. It checks blank, Apple-only, multiple Apple keys, Google
static-only and dual-network configurations, including battery-cache refresh
and no duplicate work when the tick is absent. It never uses an RF device or
actual account keys. Run from the repository root with GCC and Python:

```sh
python studio/tests/test_firmware_app.py
```

This test is also collected by the existing Studio test job. It does not
validate rolling EID cryptography, asynchronous vendor callbacks or RF behavior.
See [WCH port assessment](../wch/README.md) for the next platform's open issues.
