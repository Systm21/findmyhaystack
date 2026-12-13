## FindMyHaystack firmware for nRF51 and nRF52

Battery-optimised firmware for Nordic nRF5x chips, based on the work of [acalatrava](https://github.com/acalatrava/openhaystack-firmware)
and [Macless Haystack](https://github.com/dchristl/macless-haystack).

The tag can advertise for **Apple Find My** (OpenHaystack keys), for **Google Find Hub** (one FMDN advertisement key, the EID)
or for **both**:

| Keys flashed | Behaviour |
|---|---|
| Apple only | Apple advertisement every 5 s, next key every 30 minutes (as in Macless Haystack) |
| Google only | Find Hub advertisement every 5 s, no timer at all (lowest power) |
| Apple + Google | switches network every 10 s and advertises every 2 s |

> [!WARNING]
> Tested target: the cheap nRF51822 iBeacons (QFAA, 256 kB flash, 16 kB RAM) from the
> [iBeacon step-by-step guide](https://github.com/acalatrava/openhaystack-firmware/blob/main/apps/openhaystack-alternative/iBeacon%20StepByStep.md).
> The nRF52 build compiles but is untested.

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

# Apple only, keyfile from generate_keys.py (up to 20 keys)
python patch_firmware.py nrf nrf51_firmware.bin --apple output/ABC123_keyfile

# Google only
python patch_firmware.py nrf nrf51_firmware.bin --google <Google key, 40 hex characters>
```

The result is written to `nrf51_firmware_patched.bin` (choose another name with `-o`); the downloaded file stays unchanged,
so you can patch it again for the next tag.

### 3. Flash

With an ST-Link V2 and [OpenOCD](https://openocd.org/) (on Windows e.g. from the
[xPack OpenOCD](https://github.com/xpack-dev-tools/openocd-xpack/releases) release). Wire SWDIO, SWCLK, GND and 3.3 V as
shown in `pinout_beacon_without_case.jpg` or `pinout_waterproof_beacon_with_case.jpg`, then run in this folder:

```bash
openocd -f openocd.cfg -c "init; halt; nrf51 mass_erase; program nrf51_firmware_patched.bin; reset; exit"
```

`mass_erase` also removes the read protection of factory-programmed beacons. The `.bin` already contains the SoftDevice (S130),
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
