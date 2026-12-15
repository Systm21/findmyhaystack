# FindMyHaystack

![last commit](https://img.shields.io/github/last-commit/supaeasy/findmyhaystack)
[![Build](https://github.com/supaeasy/findmyhaystack/actions/workflows/build.yaml/badge.svg)](https://github.com/supaeasy/findmyhaystack/actions/workflows/build.yaml)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

Locate your DIY Bluetooth tags through **Apple Find My** and **Google Find Hub** at the same time, in one app, without a Mac.

FindMyHaystack is a fork of [Macless Haystack](https://github.com/dchristl/macless-haystack) and adds Google's Find Hub network
(the idea from [macless-haystack#83](https://github.com/dchristl/macless-haystack/issues/83)):

- **One tag, two networks.** The firmware for nRF51/nRF52 and ESP32 alternates between an OpenHaystack (Apple) advertisement
  and a Find Hub (FMDN) advertisement. iPhones and Android phones nearby both report its position.
- **One app.** Locations from both networks appear together on the map; each location shows which network found it, and a switch shows only Apple or only Google.
- **One endpoint.** The Docker endpoint talks to Apple (via Anisette) and to Google (via the Nova/Spot APIs of
  [GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools)). It keeps a location history for Google tags,
  because Google itself only returns the latest positions, and it keeps your DIY tags announced to Google.
- **FindMyHaystack Studio**, a desktop app for Windows (portable to macOS/Linux), creates the keys, registers the tag at
  Google, flashes it with an ST-Link or over USB and writes the import file for the app – no command line needed.
- **Rolling keys** (optional): the tag switches between several Apple keys and computes a new Google ID every 1024 seconds,
  like a commercial Find Hub tracker.
- You can also use only one of the two networks, link existing Google trackers, or keep using plain OpenHaystack tags.

<p>
<img src="images/fmh_map.jpg" width="230" alt="Map with tag list" />
<img src="images/fmh_add.jpg" width="230" alt="Add a tag" />
<img src="images/fmh_tag.jpg" width="230" alt="Tag details with both networks" />
</p>

## How it works

```
        ┌──────────── tag (nRF51 / nRF52 / ESP32) ─────────────┐
        │  Apple OpenHaystack key  ⇄  Google Find Hub EID       │
        └──────────────┬───────────────────────┬────────────────┘
              iPhones nearby           Android phones nearby
                       │                       │
                Apple Find My           Google Find Hub
                       │                       │
                       └──── endpoint (Docker) ┘
                     Anisette + Apple ID │ Google account (google_secrets.json)
                                         │
                          app (Android / web): map, history, tags
```

| | Apple Find My | Google Find Hub |
|---|---|---|
| Keys | key pair created in the app or with `generate_keys.py`; private key stays on the phone | tag registered in your Google account; the endpoint decrypts with your account keys |
| Login on the endpoint | Apple ID with SMS 2FA, Anisette server | one-time login on a desktop with Chrome (`google_setup.py`) |
| History | Apple keeps 7 days; the app stores what it has loaded for 30 days | Google returns the latest positions only; the endpoint stores them (30 days by default) |

## Setup

<details><summary>1. Prerequisites</summary>

- [Docker](https://www.docker.com/)
- [Python 3](https://www.python.org/) on a desktop computer (for `generate_keys.py`, `patch_firmware.py` and the Google login)
- For Apple: an Apple ID with 2FA by SMS
- For Google: a Google account with at least one Android device that has a screen lock, and
  [Find Hub](https://support.google.com/android/answer/3265955) enabled. In the Find Hub settings of your Android device,
  under *Find your offline devices*, choose **"With network in all areas"** if you want reports outside of busy places.
- Google Chrome on the desktop computer (only for the one-time Google login)

</details>

<details><summary>2. Endpoint (Docker)</summary>

1. Create a network and start the [Anisette server](https://github.com/Dadoum/anisette-v3-server) (only needed for Apple):

   ```bash
   docker network create fmh-network
   docker run -d --restart always --name anisette -p 6969:6969 --volume anisette-v3_data:/home/Alcoholic/.config/anisette-v3 --network fmh-network dadoum/anisette-v3-server
   ```

2. Start the endpoint in interactive mode once and log in to Apple (Apple ID, password, SMS code):

   ```bash
   docker run -it --restart unless-stopped --name findmyhaystack -p 6176:6176 --volume fmh_data:/app/endpoint/data --network fmh-network ghcr.io/supaeasy/findmyhaystack:latest
   ```

   When you see `serving at port 6176`, press `Ctrl+P Ctrl+Q` to detach (or run `docker restart findmyhaystack` from another terminal).

   *Google only?* Set `apple_enabled=false` in `config.ini` of the data volume and restart; then no Anisette server and no Apple ID are needed.

3. Set up Google Find Hub (once, on a desktop computer with Chrome):

   ```bash
   git clone https://github.com/supaeasy/findmyhaystack.git
   cd findmyhaystack
   pip install -r endpoint/requirements-google-setup.txt
   python endpoint/google_setup.py
   ```

   Chrome opens twice: log in to your Google account, then enter the screen lock PIN of one of your Android devices
   (this unlocks the keys of your Find Hub devices). **All running Chrome windows are closed by the script.**
   The result is `endpoint/data/google_secrets.json`. Copy it to the endpoint and restart:

   ```bash
   docker cp endpoint/data/google_secrets.json findmyhaystack:/app/endpoint/data/google_secrets.json
   docker restart findmyhaystack
   ```

   `google_secrets.json` gives full access to your Google account's Find Hub. Treat it like a password.

</details>

<details><summary>3. App</summary>

- Android: install `findmyhaystack.apk` from the [latest release](https://github.com/supaeasy/findmyhaystack/releases).
- Web: open the [GitHub page](https://supaeasy.github.io/findmyhaystack/) or host `webapplication.zip` yourself
  (see [SSL notes](FAQ.md#how-can-i-use-ssl-if-the-endpoint-runs-on-another-machine-than-the-ui)).
- Open **Settings**, enter the URL of your endpoint (and user/password if you set them) and tap **Test connection**.

</details>

<details><summary>4. Create a tag and flash it</summary>

**With FindMyHaystack Studio (recommended, Windows):** download `FindMyHaystackStudio.exe` from the
[latest release](https://github.com/supaeasy/findmyhaystack/releases), sign in to Google once, then
**New Tag → Flash → Add to the app**. It also saves the Google login for the endpoint (step 2).
Details: [studio/README.md](studio/README.md).

<img src="images/studio.jpg" width="700" alt="FindMyHaystack Studio" />

**With the app and the command line:**

1. In the app tap **+ → New tag**, choose a name and switch on **Google Find Hub** if you want both networks.
   The app creates the Apple key pair and registers the tag in your Google account.
2. The next screen shows the keys to flash and the matching command. Download `patch_firmware.py` and the firmware from the
   [latest release](https://github.com/supaeasy/findmyhaystack/releases) and run, for example:

   ```bash
   python patch_firmware.py nrf nrf51_firmware.bin --apple-key <Apple key> --google <Google key>
   ```

3. Flash the patched firmware, see [nRF51/nRF52](firmware/nrf5x/README.md) or [ESP32](firmware/ESP32/README.md).

Other ways to add tags:

- **Link Google tracker**: an existing Find Hub tracker (e.g. a Chipolo or Pebblebee) or a DIY tag registered with
  `python endpoint/google_setup.py --register "My tag"`.
- **From JSON file**: the `PREFIX_devices.json` of `generate_keys.py` or a file exported from this app.
- **Apple private key**: an existing OpenHaystack key.
- To add Google to an existing Apple tag later, open the tag → **Edit → Add Google Find Hub**, then flash the firmware again with both keys.

</details>

## Good to know

- **Google needs the endpoint running.** DIY tags have to be announced to Google every few days; the endpoint does this
  automatically. If it is off for more than about four days, Google stops matching reports until it runs again.
- **Google reports are sparse by default.** With *"Only in high-traffic areas"* Google only reports a tag when several
  Android phones see it. Use *"With network in all areas"* (see prerequisites) for better coverage.
- **Fixed or rolling keys.** By default the firmware uses fixed keys like OpenHaystack (Apple: the keys you flash, Google: one
  fixed ID). A fixed advertisement can be recognised by anyone scanning for it. Rolling keys (Studio or `patch_firmware.py`,
  nRF only for Google) make that much harder. Do not use these tags to track people.
- **Battery.** With both networks the nRF firmware switches network every 10 seconds and advertises every 2 seconds
  instead of every 5 seconds, so expect a shorter battery life than with one network. The ESP32 firmware switches
  network on every wake-up and keeps its power profile.
- The Android app is a separate app (`de.supaeasy.findmyhaystack`) and can be installed next to Macless Haystack.

## FAQ

See [FAQ.md](FAQ.md).

## Credits and licenses

FindMyHaystack is licensed under the [AGPL-3.0](LICENSE). It contains or builds on:

- [Macless Haystack](https://github.com/dchristl/macless-haystack) by dchristl (AGPL-3.0): endpoint, app and firmware this project is based on
- [OpenHaystack](https://github.com/seemoo-lab/openhaystack) by SEEMOO Lab (AGPL-3.0)
- [Biemster's FindMy](https://github.com/biemster/FindMy): Apple report fetching and key generation
- [Positive Security's Find You](https://github.com/positive-security/find-you): ESP32 power optimisations
- [acalatrava's openhaystack-firmware](https://github.com/acalatrava/openhaystack-firmware): nRF5x firmware
- [GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools) by leonboe1 (GPL-3.0), included in
  [`endpoint/google_findmy`](endpoint/google_findmy) with small changes for headless use (see `UPSTREAM_COMMIT` there)

## Disclaimer

This repository is for research and education. Use it only for your own belongings and at your own risk.
Apple, Find My, Google and Find Hub are trademarks of their respective owners; this project is not affiliated with them.
