# os-findmy-e (vendored, unchanged)

Runs Apple's macOS CoreADI library in an emulator, so the endpoint can log in to Apple without an
Anisette server. Source: https://github.com/sacca97/os-findmy-e, commit in `VENDORED_COMMIT`,
Copyright (c) 2026 sacca, **GPL-2.0-only** (see `LICENSE`, `THIRD_PARTY_LICENSES`).

This is a separate program, not part of the endpoint (AGPL-3.0): `endpoint/register/coreadi.py` only
starts it as its own process, in its own Python environment. Do not import these files from the
endpoint, and do not edit them here – update them from the source and change `VENDORED_COMMIT`.

Apple's library itself is not included and must not be redistributed. The endpoint can download it
from Apple on your own machine (`python endpoint/apple_login.py`).
