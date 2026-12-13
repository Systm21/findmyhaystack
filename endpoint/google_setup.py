#!/usr/bin/env python3
"""
One-time Google login for findmyhaystack.

Google's Find Hub needs a browser login and the screen lock PIN of one of your Android
devices (to unlock the end-to-end encryption keys). Both need a real Google Chrome, so
this script runs on your desktop computer, not inside the Docker container.

    pip install -r endpoint/requirements-google-setup.txt
    python endpoint/google_setup.py                 # login, list trackers
    python endpoint/google_setup.py --register "Keys"   # also register a new DIY tag
    python endpoint/google_setup.py --register "Keys" --rolling   # ... with rotating EIDs (nRF only)

FindMyHaystack Studio (desktop app) does all of this with a GUI.

The result is written to endpoint/data/google_secrets.json. Copy that file into the data
folder (volume) of your findmyhaystack endpoint and restart it.

WARNING: The login helper closes all running Chrome windows before it starts.
Treat google_secrets.json like a password: it grants access to your Google account.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import google_service  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description='Google Find Hub login for findmyhaystack')
    parser.add_argument('--secrets', default=os.path.join(HERE, 'data', 'google_secrets.json'),
                        help='where to store the Google secrets (default: endpoint/data/google_secrets.json)')
    parser.add_argument('--register', metavar='NAME',
                        help='register a new DIY tag with this name and print its advertisement key')
    parser.add_argument('--rolling', action='store_true',
                        help='register the tag with rotating EIDs (needs the findmyhaystack nRF firmware v0.2+)')
    args = parser.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.secrets)), exist_ok=True)
    google_service.prepare_environment(os.path.abspath(args.secrets), headless=False)

    print('findmyhaystack – Google Find Hub setup')
    print('=' * 60)
    print('A Chrome window opens twice: first log in with your Google account,')
    print('then enter the screen lock PIN of one of your Android devices.')
    print('NOTE: all running Chrome windows will be closed.\n')

    service = google_service.GoogleFindMyService(args.secrets, os.path.join(HERE, 'data', 'google_history.json'))

    from SpotApi.GetEidInfoForE2eeDevices.get_owner_key import get_owner_key
    devices = service.list_devices(force=True)
    get_owner_key()  # forces the end-to-end key retrieval now, not later on the server

    print('\nYour Google Find Hub devices:')
    for d in devices:
        print(f"  {d['kind']:8} {d['name']:30} {d['id']}")

    if args.register:
        result = service.register_custom_tracker(args.register, rolling=args.rolling)
        print('\nNew DIY tag registered:')
        print(f"  Name:              {result['name']}")
        print(f"  Google device id:  {result['id']}")
        if result['rolling']:
            print(f"  Identity key:      {result['eik']}  (hex, 32 bytes)")
            print(f"  Pairing date:      {result['pairDate']}")
            print('  Keep both values: they are not shown again. Patch them into the nRF firmware with')
            print(f"  patch_firmware.py nrf ... --google-eik {result['eik']} --google-pair-date {result['pairDate']}")
            print('  right before flashing (the tag clock is set when patching), then link the device id in the app.')
        else:
            print(f"  Advertisement key: {result['eid']}  (hex, 20 bytes)")
            print('  Keep this key: it is not shown again. Flash it with the findmyhaystack firmware')
            print('  (see README.md, step 4) and link the device id in the app.')

    print(f'\nDone. Copy {args.secrets} into the data folder of your endpoint and restart it.')


if __name__ == '__main__':
    main()
