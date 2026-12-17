# FindMyHaystack Studio

A small desktop app that sets up DIY trackers for **Apple Find My** and **Google Find Hub** – no command line needed.

<p>
<img src="../images/studio_new.jpg" width="410" alt="New tag with rolling keys for Apple and Google" />
<img src="../images/studio_flash.jpg" width="410" alt="Battery estimate, wiring and the flashed tag" />
</p>

* **New Tag** – name, color and icon (the same icons as in the app); creates the Apple keys and registers the tag in your Google account, for one or both networks
* **Rolling keys** (optional)
  * Apple: the tag switches between up to 50 keys, every 15 minutes to 4 hours
  * Google: the tag computes a new ID every 1024 seconds, like a commercial Find Hub tracker (nRF51/nRF52)
* **Sending and battery** (nRF) – how often the tag sends for Google and for Apple, how often it switches between the two, and how long
  the battery should last with that. Changes take effect with the next flashing
* **Flash** – nRF51, nRF52810 and nRF52832 with an ST-Link V2 (OpenOCD is included), ESP32 over USB (esptool is included).
  An nRF52 is asked for its type before anything is erased, and a read-protected one is unlocked
* **Add to the app** – saves an import file for the FindMyHaystack app (+ › From JSON file)
* **Google account** – the one-time Chrome login, and the login file for your endpoint

## Download

Windows: `FindMyHaystackStudio.exe` from the [latest release](https://github.com/supaeasy/findmyhaystack/releases). It is a single file, no installation.
Windows SmartScreen may warn because the file is not signed – choose *More info › Run anyway*.

For nRF tags you need an **ST-Link V2** and its USB driver ([STSW-LINK009](https://www.st.com/en/development-tools/stsw-link009.html)).
For the Google login you need **Google Chrome**.

## How a tag is set up

1. **New Tag**: name, color, hardware, networks. Turn on rolling keys if you like.
2. **Flash**: connect the tag to the ST-Link (SWDIO, SWCLK, GND, 3.3 V – the app shows where the pins are),
   *Check connection*, then *Flash Tag*. Flashing erases the chip. For three common beacons there is a 3D-printable jig, so you
   do not have to solder: [YJ-15044](../hardware/jig-yj15044/README.md), [beacon without case](../hardware/jig-nrf51822-beacon/README.md)
   and [Holyiot 21011](../hardware/jig-holyiot-21011/README.md).
3. **Add to the app**: *Save…* the import file, copy it to your phone and import it in the app.

**Changing how a tag sends later**: open it in the Studio, choose the new values under *Sending and battery*, connect it to the ST-Link and click
*Flash Again*. It keeps its keys and its place in your Google account, so it stays the same tag: you do not have to add it to the app again,
and its location history stays. This needs the computer the tag was created on, because its keys are stored there. It does not work
over Bluetooth; the tags only send and do not accept connections.

For Google you also need your [findmyhaystack endpoint](../README.md) with the Google login
(*Google account › Login for the endpoint*): it fetches the reports and announces the tag's IDs to Google every 12 hours.

## Fixed or rolling keys?

| | Fixed | Rolling |
|---|---|---|
| Apple | one key, like OpenHaystack | 2–50 keys, switched every 15 min – 4 h; the app asks Apple for all of them |
| Google | one ID (works with every findmyhaystack firmware) | new ID every 1024 s, computed on the tag from a secret key and its own clock |
| Recognizable by others | yes, wherever it goes | much harder |
| Hardware | nRF51, nRF52, ESP32 | nRF51, nRF52 (Google rolling not on ESP32 yet) |

**Google rolling and the tag's clock:** the clock is set when you flash and saved in the tag every 30 minutes.
After a battery change it continues from the last saved value; the endpoint announces IDs up to 24 hours back,
so short breaks don't matter. If the tag had no power for more than a day, flash it again.

## Where are my keys?

In `%APPDATA%\FindMyHaystack Studio` (macOS: `~/Library/Application Support/FindMyHaystack Studio`,
Linux: `~/.local/share/findmyhaystack-studio`): `tags.json` with the private keys of your tags and
`google_secrets.json` with the Google login. Both are as sensitive as passwords.
Removing a tag in the Studio does not remove it from the app or from your Google account.

## Run from source (Windows, macOS, Linux)

```
pip install -r studio/requirements.txt
python studio/findmyhaystack_studio.py
```

Put the firmware next to it (`studio/firmware/nrf51_firmware.bin`, `nrf52810_firmware.bin`, `nrf52_firmware.bin`, `esp32/…` from a release)
and install OpenOCD (macOS: `brew install open-ocd`, Linux: your package manager) for nRF tags.
The UI is plain HTML/CSS/JS in `studio/ui` (pywebview); open `ui/index.html?mock` in a browser to work on it without Python.

The Windows build is made by GitHub Actions (`studio-windows` in `.github/workflows/build.yaml`) with PyInstaller (`studio/studio.spec`).
The same spec builds on macOS and Linux.
