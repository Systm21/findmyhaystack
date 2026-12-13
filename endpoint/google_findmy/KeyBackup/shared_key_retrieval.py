#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#
import os
from binascii import unhexlify

from Auth.token_cache import get_cached_value_or_set
from Auth.auth_flow import _ensure_interactive


def _retrieve_shared_key():
    _ensure_interactive("end-to-end encryption key")
    from KeyBackup.shared_key_flow import request_shared_key_flow
    print("""[SharedKeyRetrieval] You need to log in again to access end-to-end encrypted keys to decrypt location reports.
> This script will now open Google Chrome on your device. 
> Make that you allow Python (or PyCharm) to control Chrome (macOS only).
    """)

    # Press enter to continue (findmyhaystack: not in the desktop app, which asks before starting)
    if os.environ.get('GOOGLE_FINDMY_NO_PROMPT') != '1':
        input("[SharedKeyRetrieval] Press 'Enter' to continue...")

    shared_key = request_shared_key_flow()

    return shared_key


def get_shared_key() -> bytes:
    return unhexlify(get_cached_value_or_set('shared_key', _retrieve_shared_key))


if __name__ == '__main__':
    print(get_shared_key())