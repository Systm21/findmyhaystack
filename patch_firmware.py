#!/usr/bin/env python3
"""
Writes your Apple Find My keys and/or your Google Find Hub advertisement key (EID)
into a findmyhaystack firmware. Works on Windows, macOS and Linux (no xxd/dd needed).

nRF51 / nRF52 (patches the firmware binary):

    python patch_firmware.py nrf nrf51_firmware.bin --apple output/ABC123_keyfile --google 0a1b...(40 hex chars)

ESP32 (creates the key partition, flashed at 0x110000):

    python patch_firmware.py esp32 --apple output/ABC123_keyfile --google 0a1b... -o keys.bin

Instead of a keyfile you can pass Apple advertisement keys directly (Base64, as shown in the app):

    python patch_firmware.py nrf nrf51_firmware.bin --apple-key AbCd...= --google 0a1b...

Leave out the Apple or the Google part for a single-network tag.
The Google key comes from the app (Accessory > Google Find Hub > Register new tag)
or from 'python endpoint/google_setup.py --register NAME'.
"""

import argparse
import base64
import binascii
import os
import sys

APPLE_MARKER = b'OFFLINEFINDINGPUBLICKEYHERE!'
GOOGLE_MARKER = b'GOOGLE_FINDHUB_EID!!'
APPLE_KEY_LEN = 28
MAX_APPLE_KEYS_NRF = 20
GOOGLE_EID_LEN = 20


def read_apple_keyfile(path):
    data = open(path, 'rb').read()
    count = data[0]
    keys = data[1:1 + count * APPLE_KEY_LEN]
    if count == 0 or len(keys) != count * APPLE_KEY_LEN:
        sys.exit(f'{path} is not a valid keyfile (expected {count} keys of {APPLE_KEY_LEN} bytes)')
    return count, keys


def apple_keys_from_args(args):
    """Returns (count, concatenated 28 byte keys) from --apple and/or --apple-key."""
    count, keys = 0, b''
    if args.apple:
        count, keys = read_apple_keyfile(args.apple)
    for value in args.apple_key or []:
        key = base64.b64decode(value.strip())
        if len(key) != APPLE_KEY_LEN:
            sys.exit(f'An Apple advertisement key must be {APPLE_KEY_LEN} bytes, got {len(key)}')
        count, keys = count + 1, keys + key
    return count, keys


def parse_google_eid(value):
    value = value.strip()
    try:
        eid = binascii.unhexlify(value.replace(' ', '').replace(':', ''))
    except binascii.Error:
        eid = base64.b64decode(value)
    if len(eid) != GOOGLE_EID_LEN:
        sys.exit(f'The Google advertisement key must be {GOOGLE_EID_LEN} bytes (40 hex characters), got {len(eid)}')
    return eid


def find_unique(data, marker, what):
    first = data.find(marker)
    if first < 0:
        sys.exit(f'{what} placeholder not found – is this a findmyhaystack firmware that was not patched before?')
    if data.find(marker, first + 1) >= 0:
        sys.exit(f'{what} placeholder found more than once, refusing to patch')
    return first


def patch_nrf(args):
    firmware = bytearray(open(args.firmware, 'rb').read())
    count, keys = apple_keys_from_args(args)
    if count:
        if count > MAX_APPLE_KEYS_NRF:
            sys.exit(f'The nRF firmware supports at most {MAX_APPLE_KEYS_NRF} keys')
        offset = find_unique(firmware, APPLE_MARKER, 'Apple key')
        firmware[offset:offset + len(keys)] = keys
        print(f'Apple Find My: {count} key(s) written at offset {offset}')
    if args.google:
        eid = parse_google_eid(args.google)
        offset = find_unique(firmware, GOOGLE_MARKER, 'Google EID')
        firmware[offset:offset + GOOGLE_EID_LEN] = eid
        print(f'Google Find Hub: EID written at offset {offset}')

    out = args.output or os.path.splitext(args.firmware)[0] + '_patched.bin'
    open(out, 'wb').write(firmware)
    print(f'Patched firmware: {out}')
    print('Flash it, e.g.: openocd -f interface/stlink.cfg -f target/nrf51.cfg '
          f'-c "init; halt; nrf51 mass_erase; program {os.path.basename(out)}; reset; exit"')


def patch_esp32(args):
    partition = bytearray()
    count, keys = apple_keys_from_args(args)
    if count:
        partition += bytes([count]) + keys
        print(f'Apple Find My: {count} key(s)')
    else:
        partition += bytes([0])
    if args.google:
        partition += b'FMDN' + parse_google_eid(args.google)
        print('Google Find Hub: EID added')
    out = args.output or 'findmyhaystack_keys.bin'
    open(out, 'wb').write(partition)
    print(f'Key partition: {out}  (flash it at 0x110000, see firmware/ESP32/README.md)')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='target', required=True)
    nrf = sub.add_parser('nrf', help='patch an nRF51/nRF52 firmware binary')
    nrf.add_argument('firmware', help='nrf51_firmware.bin or nrf52_firmware.bin')
    esp = sub.add_parser('esp32', help='create the key partition for the ESP32 firmware')
    for p in (nrf, esp):
        p.add_argument('--apple', metavar='KEYFILE', help='PREFIX_keyfile created by generate_keys.py')
        p.add_argument('--apple-key', metavar='BASE64', action='append',
                       help='Apple advertisement key (Base64), can be given several times')
        p.add_argument('--google', metavar='EID', help='Google advertisement key (40 hex characters or Base64)')
        p.add_argument('-o', '--output', help='output file')
    args = parser.parse_args()
    if not args.apple and not args.apple_key and not args.google:
        parser.error('give --apple/--apple-key and/or --google')
    patch_nrf(args) if args.target == 'nrf' else patch_esp32(args)


if __name__ == '__main__':
    main()
