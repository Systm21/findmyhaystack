#!/usr/bin/env python3
"""
Writes your Apple Find My keys and/or your Google Find Hub key into a findmyhaystack firmware.
Works on Windows, macOS and Linux (no xxd/dd needed). FindMyHaystack Studio does the same with a GUI.

nRF51 / nRF52 (patches the firmware binary):

    python patch_firmware.py nrf nrf51_firmware.bin --apple output/ABC123_keyfile --google 0a1b...(40 hex chars)

ESP32 (creates the key partition, flashed at 0x110000):

    python patch_firmware.py esp32 --apple output/ABC123_keyfile --google 0a1b... -o keys.bin

Instead of a keyfile you can pass Apple advertisement keys directly (Base64, as shown in the app):

    python patch_firmware.py nrf nrf51_firmware.bin --apple-key AbCd...= --google 0a1b...

Leave out the Apple or the Google part for a single-network tag.
The Google key comes from the app (Accessory > Google Find Hub > Register new tag)
or from 'python endpoint/google_setup.py --register NAME'.

How often the tag sends (nRF51/nRF52 only):

  * --google-interval MS      Google advertising interval, default 1000 ms with both networks, else 2000 ms.
  * --apple-adv-interval MS   Apple advertising interval, default 1000 ms with both networks, else 5000 ms.
  * --network-interval S      a tag with both networks sends only one at a time and switches to the
                              other every S seconds (default 10).

Rolling keys (nRF51/nRF52 only):

  * Apple: pass several keys (keyfile with -n > 1 or --apple-key several times); the tag switches
    to the next one every --apple-interval minutes (default 30).
  * Google: instead of a static EID pass the identity key and pairing date of a tag registered
    with rolling EIDs ('google_setup.py --register NAME --rolling'):
        --google-eik 64 hex chars --google-pair-date UNIX_TIME
    The tag then computes a new EID every 1024 seconds. Its clock is set when patching,
    so flash the result right away.
"""

import argparse
import base64
import binascii
import os
import struct
import sys
import time

APPLE_MARKER = b'OFFLINEFINDINGPUBLICKEYHERE!'
GOOGLE_MARKER = b'GOOGLE_FINDHUB_EID!!'
CONFIG_MARKER = b'FMH_CONFIG_V1!!!'
APPLE_KEY_LEN = 28
MAX_APPLE_KEYS_NRF = 50
GOOGLE_EID_LEN = 20
GOOGLE_EIK_LEN = 32
CONFIG_FLAG_GOOGLE_ROLLING = 0x01
ESP32_KEY_PARTITION_OFFSET = 0x110000


class PatchError(Exception):
    pass


# ---------------------------------------------------------------------------- parsing

def read_apple_keyfile(path):
    data = open(path, 'rb').read()
    count = data[0] if data else 0
    keys = data[1:1 + count * APPLE_KEY_LEN]
    if count == 0 or len(keys) != count * APPLE_KEY_LEN:
        raise PatchError(f'{path} is not a valid keyfile (expected {count} keys of {APPLE_KEY_LEN} bytes)')
    return [keys[i * APPLE_KEY_LEN:(i + 1) * APPLE_KEY_LEN] for i in range(count)]


def parse_apple_key(value):
    key = base64.b64decode(value.strip())
    if len(key) != APPLE_KEY_LEN:
        raise PatchError(f'An Apple advertisement key must be {APPLE_KEY_LEN} bytes, got {len(key)}')
    return key


def parse_bytes(value, length, what):
    value = value.strip()
    try:
        data = binascii.unhexlify(value.replace(' ', '').replace(':', ''))
    except binascii.Error:
        data = base64.b64decode(value)
    if len(data) != length:
        raise PatchError(f'{what} must be {length} bytes ({2 * length} hex characters), got {len(data)}')
    return data


def parse_google_eid(value):
    return parse_bytes(value, GOOGLE_EID_LEN, 'The Google advertisement key (EID)')


def parse_google_eik(value):
    return parse_bytes(value, GOOGLE_EIK_LEN, 'The Google identity key (EIK)')


# ---------------------------------------------------------------------------- patching (also used by FindMyHaystack Studio)

def _find_unique(data, marker, what):
    first = data.find(marker)
    if first < 0:
        raise PatchError(f'{what} placeholder not found – is this a findmyhaystack firmware that was not patched before?')
    if data.find(marker, first + 1) >= 0:
        raise PatchError(f'{what} placeholder found more than once, refusing to patch')
    return first


def _require_slot(data, offset, size, label):
    if offset < 0 or size < 0 or offset + size > len(data):
        raise PatchError(f'{label} slot extends beyond the end of the firmware')


def _checked_nrf_credential(value, length, label):
    if not isinstance(value, (bytes, bytearray, memoryview)):
        raise PatchError(f'{label} must contain exactly {length} bytes')
    value = bytes(value)
    if len(value) != length:
        raise PatchError(f'{label} must contain exactly {length} bytes')
    if value == bytes(length) or value == bytes([255]) * length:
        raise PatchError(f'{label} must not be empty or erased')
    return value


def patch_nrf_firmware(firmware, apple_keys=(), apple_interval_minutes=0, google_eid=None,
                       google_eik=None, google_pair_date=None, now=None, google_interval_ms=None,
                       apple_adv_interval_ms=None, network_interval_s=None):
    """
    Returns a patched copy of an nRF51/nRF52 firmware image and a list of log lines.

    apple_keys:      list of 28 byte Apple advertisement keys (rotated in this order)
    google_eid:      20 byte static EID, or
    google_eik/google_pair_date: identity key and pairing date (unix time) for rolling EIDs
    apple_interval_minutes: how often the tag changes to the next Apple key
    google_interval_ms: how often the Google advertisement is sent (100..10000, None = firmware default: 1000 with
                         both networks, else 2000)
    apple_adv_interval_ms: the same for Apple (None = firmware default: 1000 with both networks, else 5000)
    network_interval_s: how long one network is sent before the other (2..60, None = firmware default 10)
    """
    firmware = bytearray(firmware)
    log = []
    apple_keys = [_checked_nrf_credential(key, APPLE_KEY_LEN, 'Apple key')
                  for key in apple_keys]
    if google_eid is not None:
        google_eid = _checked_nrf_credential(google_eid, GOOGLE_EID_LEN, 'Google EID')
    if google_eik is not None:
        google_eik = _checked_nrf_credential(google_eik, GOOGLE_EIK_LEN, 'Google identity key')
    if google_eid is not None and google_eik is not None:
        raise PatchError('Give either a static Google EID or a rolling identity key, not both')
    if apple_keys:
        if len(apple_keys) > MAX_APPLE_KEYS_NRF:
            raise PatchError(f'The nRF firmware supports at most {MAX_APPLE_KEYS_NRF} Apple keys')
        offset = _find_unique(firmware, APPLE_MARKER, 'Apple key')
        blob = b''.join(apple_keys)
        _require_slot(firmware, offset, len(blob), 'Apple key')
        # The marker is followed by zero-initialized unused slots in the
        # supported firmware. Never overwrite unrelated, nonblank bytes.
        if any(firmware[offset + len(APPLE_MARKER):offset + len(blob)]):
            raise PatchError('Apple key slots overlap nonblank firmware data')
        firmware[offset:offset + len(blob)] = blob
        log.append(f'Apple Find My: {len(apple_keys)} key(s) written at offset {offset}')
    if google_eid is not None:
        offset = _find_unique(firmware, GOOGLE_MARKER, 'Google EID')
        firmware[offset:offset + GOOGLE_EID_LEN] = google_eid
        log.append(f'Google Find Hub: static EID written at offset {offset}')

    interval = int(apple_interval_minutes or 0)
    if not 0 <= interval <= 0xFFFF:
        raise PatchError('The Apple key interval must be between 1 and 65535 minutes')
    google_used = google_eid is not None or google_eik is not None
    google_interval = int(google_interval_ms or 0) if google_used else 0
    if google_interval and not 100 <= google_interval <= 10000:
        raise PatchError('The Google advertising interval must be between 100 and 10000 ms')
    apple_adv_interval = int(apple_adv_interval_ms or 0) if apple_keys else 0
    if apple_adv_interval and not 100 <= apple_adv_interval <= 10000:
        raise PatchError('The Apple advertising interval must be between 100 and 10000 ms')
    network_interval = int(network_interval_s or 0) if apple_keys and google_used else 0
    if network_interval and not 2 <= network_interval <= 60:
        raise PatchError('The tag can switch between the networks every 2 to 60 seconds')
    if google_eik is not None or (interval and len(apple_keys) > 1) or google_interval or apple_adv_interval \
            or network_interval:
        try:
            config_offset = _find_unique(firmware, CONFIG_MARKER, 'Settings')
        except PatchError:
            raise PatchError('This firmware has no settings block – rolling keys need findmyhaystack firmware v0.2 or newer')
        _require_slot(firmware, config_offset, 64, 'Settings')
        if any(firmware[config_offset + 62:config_offset + 64]):
            raise PatchError('Settings reserved bytes must be zero')
        flags = 0
        counter = 0
        eik = bytes(GOOGLE_EIK_LEN)
        if google_eik is not None:
            if google_pair_date is None:
                raise PatchError('Rolling Google keys need the pairing date of the tag')
            now = int(time.time()) if now is None else int(now)
            counter = now - int(google_pair_date)
            if counter < 0:
                raise PatchError('The pairing date lies in the future – check the clock of this computer')
            if counter > 0xFFFFFFFF:
                raise PatchError('The pairing time counter exceeds the supported range')
            flags |= CONFIG_FLAG_GOOGLE_ROLLING
            eik = google_eik
            log.append(f'Google Find Hub: rolling EIDs, clock set to {counter} s after pairing')
        if interval and len(apple_keys) > 1:
            log.append(f'Apple Find My: switching keys every {interval} minutes')
        if apple_adv_interval:
            log.append(f'Apple Find My: advertising every {apple_adv_interval} ms')
        if google_interval:
            log.append(f'Google Find Hub: advertising every {google_interval} ms')
        if network_interval:
            log.append(f'Switching between the networks every {network_interval} s')
        settings = struct.pack('<BBHI', flags, 0, interval, counter) + eik + \
            struct.pack('<HHH', google_interval, apple_adv_interval, network_interval)
        start = config_offset + len(CONFIG_MARKER)
        firmware[start:start + len(settings)] = settings
    return bytes(firmware), log


def build_esp32_key_partition(apple_keys=(), google_eid=None):
    """Key partition for the ESP32 firmware: [count][count * 28 byte keys]["FMDN"][20 byte EID]."""
    apple_keys = list(apple_keys)
    if len(apple_keys) > 255:
        raise PatchError('Too many Apple keys')
    partition = bytes([len(apple_keys)]) + b''.join(apple_keys)
    if google_eid is not None:
        partition += b'FMDN' + google_eid
    return partition


# ---------------------------------------------------------------------------- command line

def _apple_keys_from_args(args):
    keys = read_apple_keyfile(args.apple) if args.apple else []
    keys += [parse_apple_key(v) for v in (args.apple_key or [])]
    return keys


def _cli_nrf(args):
    firmware = open(args.firmware, 'rb').read()
    patched, log = patch_nrf_firmware(
        firmware,
        apple_keys=_apple_keys_from_args(args),
        apple_interval_minutes=args.apple_interval or 0,
        google_eid=parse_google_eid(args.google) if args.google else None,
        google_eik=parse_google_eik(args.google_eik) if args.google_eik else None,
        google_pair_date=args.google_pair_date,
        google_interval_ms=args.google_interval,
        apple_adv_interval_ms=args.apple_adv_interval,
        network_interval_s=args.network_interval)
    for line in log:
        print(line)
    out = args.output or os.path.splitext(args.firmware)[0] + '_patched.bin'
    open(out, 'wb').write(patched)
    print(f'Patched firmware: {out}')
    print('Flash it right away, e.g. (nRF52: target/nrf52.cfg): openocd -f interface/stlink.cfg -f target/nrf51.cfg '
          f'-c "init; halt; nrf5 mass_erase; program {os.path.basename(out)} 0x0 verify; reset; exit"')


def _cli_esp32(args):
    if args.google_eik:
        raise PatchError('Rolling Google keys are only supported by the nRF51/nRF52 firmware so far')
    keys = _apple_keys_from_args(args)
    partition = build_esp32_key_partition(keys, parse_google_eid(args.google) if args.google else None)
    if keys:
        print(f'Apple Find My: {len(keys)} key(s)')
    if args.google:
        print('Google Find Hub: EID added')
    out = args.output or 'findmyhaystack_keys.bin'
    open(out, 'wb').write(partition)
    print(f'Key partition: {out}  (flash it at 0x110000, see firmware/ESP32/README.md)')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='target', required=True)
    nrf = sub.add_parser('nrf', help='patch an nRF51/nRF52 firmware binary')
    nrf.add_argument('firmware', help='nrf51_firmware.bin, nrf52810_firmware.bin or nrf52_firmware.bin')
    esp = sub.add_parser('esp32', help='create the key partition for the ESP32 firmware')
    for p in (nrf, esp):
        p.add_argument('--apple', metavar='KEYFILE', help='PREFIX_keyfile created by generate_keys.py')
        p.add_argument('--apple-key', metavar='BASE64', action='append',
                       help='Apple advertisement key (Base64), can be given several times')
        p.add_argument('--apple-interval', metavar='MINUTES', type=int,
                       help='with several Apple keys: minutes between key changes (default 30)')
        p.add_argument('--google', metavar='EID', help='static Google advertisement key (40 hex characters or Base64)')
        p.add_argument('--google-eik', metavar='HEX', help='Google identity key of a rolling tag (64 hex characters)')
        p.add_argument('--google-pair-date', metavar='UNIX_TIME', type=int,
                       help='pairing date of the rolling Google tag')
        p.add_argument('--google-interval', metavar='MS', type=int,
                       help='nRF only: send the Google advertisement every MS milliseconds '
                            '(100-10000, default 1000 with both networks, else 2000; shorter = noticed sooner, battery runs out sooner)')
        p.add_argument('--apple-adv-interval', metavar='MS', type=int,
                       help='nRF only: send the Apple advertisement every MS milliseconds '
                            '(100-10000, default 1000 with both networks, else 5000)')
        p.add_argument('--network-interval', metavar='SECONDS', type=int,
                       help='nRF only: with both networks, switch to the other one every SECONDS seconds (2-60, default 10)')
        p.add_argument('-o', '--output', help='output file')
    args = parser.parse_args()
    if not args.apple and not args.apple_key and not args.google and not args.google_eik:
        parser.error('give --apple/--apple-key and/or --google/--google-eik')
    try:
        _cli_nrf(args) if args.target == 'nrf' else _cli_esp32(args)
    except PatchError as e:
        sys.exit(str(e))


if __name__ == '__main__':
    main()
