## FindMyHaystack firmware for ESP32

This project contains a battery-optimzed PoC firmware for Espressif ESP32 chips (like ESP32-WROOM or ESP32-WROVER, but _not_ ESP32-S2).
After flashing, the device sends Bluetooth Low Energy advertisements for [Apple's Find My network](https://developer.apple.com/find-my/),
for Google Find Hub, or for both. It wakes up regularly; with Apple keys it moves to the next key every 30 minutes, and with
both networks it alternates between the Apple and the Google advertisement on every wake-up.

### Requirements

- [Esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32/installation.html) installed *or*
- [Espressif's Flash Download Tools](https://www.espressif.com/en/support/download/other-tools) installed if you prefer a graphical way

### Deploy the Firmware

- Download and unpack `esp32-firmware.zip` and `patch_firmware.py` from the [latest release](https://github.com/supaeasy/findmyhaystack/releases)
- Create the key partition with the keys from the app (or a `PREFIX_keyfile` from `generate_keys.py`):

```bash
# both networks
python patch_firmware.py esp32 --apple-key "<Apple key, Base64>" --google <Google key, 40 hex characters> -o keys.bin
# Apple only, keyfile from generate_keys.py
python patch_firmware.py esp32 --apple PREFIX_keyfile -o keys.bin
```

- Flash firmware and key partition:

```bash
esptool.py write_flash 0x1000  bootloader.bin \
                0x8000  partitions.bin \
                0x10000 firmware.bin \
                0x110000 keys.bin
```

A plain `PREFIX_keyfile` from Macless Haystack still works as key partition (Apple only).

If any problem occurs, erase flash manually before flashing:

```bash
esptool.py erase_flash
```

> [!NOTE]  
> You might need to reset your device after running the script before it starts sending advertisements.
