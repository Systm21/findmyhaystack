"""
Apple login without an Anisette server: Apple's own macOS library (CoreADI) in an emulator.

The emulator is os-findmy-e (GPL-2.0-only, endpoint/external/os-findmy-e). It is a separate program
and is only ever started as one, in its own Python environment. File names and arguments are those of
macless-haystack 3, so a data folder of it can be used as it is.

Files in the data folder:
    CoreADI.x86_64   Apple's library (not redistributable; install_library() gets it from Apple)
    macos-adi/       the emulated Mac: its identity and key store. The login only works with it.
    auth_adi.json    the Find My token of the login
"""
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from endpoint import mh_config

logger = logging.getLogger()

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'external', 'os-findmy-e', 'tools')
LIBRARY = 'CoreADI.x86_64'
# Slice of iTunes 12.8.3 that os-findmy-e knows (BUILDS in adi_run.py)
LIBRARY_SHA256 = '2eafc3c79c7f41a8afbfbeaaf23ee5dab5ad5bda55ec8e54dbc0ddf1d20ce630'
LIBRARY_IN_INSTALLER = ('coreadi-pkg/rootfs/System/Library/PrivateFrameworks/CoreADI.framework/'
                        'Versions/A/CoreADI.x86_64')
DOWNLOAD_MB = 292
NEEDED_DISK_BYTES = 1_000_000_000

# The Mac the emulated library describes itself as; all values belong to the same macOS release.
# It must say 'Mac OS X': Apple answers 'macOS', the default of os-findmy-e, with HTTP 503 (December 2026).
USER_AGENT = 'akd/1.0 CFNetwork/1404.0.5 Darwin/22.3.0'
CLIENT_INFO = '<MacBookPro13,2> <Mac OS X;13.1;22C65> <com.apple.AuthKit/1 (com.apple.akd/1.0)>'

OTP_WINDOW_SECONDS = 30
RESYNC_PAUSE_SECONDS = 10 * 60

_lock = threading.Lock()  # one emulator at a time, they share the key store
_headers = None
_headers_window = None
_last_resync = 0


class CoreAdiError(Exception):
    pass


def library_path():
    return os.path.join(mh_config.getConfigPath(), LIBRARY)


def state_path():
    return os.path.join(mh_config.getConfigPath(), 'macos-adi')


def python():
    """The interpreter of the emulator's own environment (Docker image: /opt/coreadi)."""
    path = os.environ.get('COREADI_PYTHON', '/opt/coreadi/bin/python')
    return path if os.path.isfile(path) else sys.executable


def has_library():
    return os.path.isfile(library_path())


def _run(script, *args, capture=False, env=None, timeout=None):
    command = [python(), os.path.join(TOOLS, script), *args]
    environment = dict(os.environ, COREADI_PATH=library_path(), **(env or {}))
    try:
        return subprocess.run(command, env=environment, check=True, text=True, timeout=timeout, capture_output=capture)
    except subprocess.TimeoutExpired:
        raise CoreAdiError(f'{script} did not finish within {timeout} s') from None
    except subprocess.CalledProcessError as e:
        lines = (e.stderr or '').strip().splitlines()
        raise CoreAdiError(f'{script} failed' + (f': {lines[-1]}' if lines else f' (exit code {e.returncode})')) from None


# ---------------------------------------------------------------------- library

def install_library():
    """Downloads iTunes 12.8.3 from Apple and takes the CoreADI library out of it."""
    with tempfile.TemporaryDirectory(prefix='coreadi-') as folder:
        if shutil.disk_usage(folder).free < NEEDED_DISK_BYTES:
            raise CoreAdiError(f'Unpacking iTunes needs about 1 GB of free disk space in {folder}')
        _run('fetch_mac_coreadi.py', '--dest', folder)
        with open(os.path.join(folder, *LIBRARY_IN_INSTALLER.split('/')), 'rb') as f:
            data = f.read()
    if hashlib.sha256(data).hexdigest() != LIBRARY_SHA256:
        raise CoreAdiError('The library in the iTunes installer is not the expected one')
    _write(library_path(), data)


def _write(path, data):
    """Complete or not at all, readable for the owner only."""
    tmp = path + '.tmp'
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_BINARY', 0), 0o600), 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def _set_client_info():
    """os-findmy-e stores its own default in the identity; resync.py would be refused with it."""
    path = os.path.join(state_path(), 'identity.json')
    with open(path) as f:
        identity = json.load(f)
    if identity.get('client_info') != CLIENT_INFO:
        identity['client_info'] = CLIENT_INFO
        _write(path, json.dumps(identity, indent=2).encode())


# ---------------------------------------------------------------------- login

def login(username, password, sms):
    """
    Logs in to Apple and stores the token in auth_adi.json. Asks for the second factor on the terminal.
    An existing login stays in place until the new one has succeeded.
    """
    global _headers
    if not has_library():
        raise CoreAdiError(f'{library_path()} is missing')
    state = state_path()
    session = state + '-session.json'
    if not os.path.isfile(os.path.join(state, 'identity.json')):
        logger.info('Registering the emulated Mac with Apple')
        os.makedirs(state, mode=0o700, exist_ok=True)
        _run('machoadi/mac_anisette.py', 'provision', '--state', state, capture=True, timeout=300)
    _set_client_info()
    try:
        # Name and password go through the environment of this one process, never its arguments
        _run('machoadi/auth_probe.py', '--macadi', state, '--state-dir', state + '-auth', '--auto-resync',
             '--consistent-user-agent', '--client-info', CLIENT_INFO, *(['--sms', '0'] if sms else []),
             '--save-session', session, env={'APPLE_ID': username, 'APPLE_PASSWORD': password})
        with open(session) as f:
            value = json.load(f)
    finally:
        if os.path.exists(session):
            os.remove(session)
    if not value.get('dsid') or not value.get('searchPartyToken'):
        raise CoreAdiError('Apple accepted the login but returned no Find My token')
    _write(mh_config.getCoreAdiAuthFile(),
           json.dumps({'dsid': value['dsid'], 'searchPartyToken': value['searchPartyToken']}).encode())
    with _lock:
        _headers = None


# ---------------------------------------------------------------------- requests

def generate_headers():
    """The headers that identify the emulated Mac. They change every 30 seconds."""
    global _headers, _headers_window
    with _lock:
        window = int(time.time()) // OTP_WINDOW_SECONDS
        if _headers is None or _headers_window != window:
            result = _run('machoadi/mac_anisette.py', 'headers', '--state', state_path(), capture=True, timeout=180)
            _headers = dict(json.loads(result.stdout), **{'X-MMe-Client-Info': CLIENT_INFO, 'User-Agent': USER_AGENT})
            _headers_window = window
        return dict(_headers)


def resync():
    """
    Apple sometimes wants a machine to synchronize before it accepts it again. Returns True if that was
    the case and helped, so the refused request is worth repeating. Runs at most every 10 minutes.
    """
    global _headers, _last_resync
    with _lock:
        if time.time() - _last_resync < RESYNC_PAUSE_SECONDS:
            return False
        _last_resync = time.time()
        try:
            _set_client_info()
            result = _run('machoadi/resync.py', '--state', state_path(), '--rounds', '1', '--max-requests', '6',
                          capture=True, timeout=300)
            outcome = json.loads(result.stdout.strip().splitlines()[-1])['summary'][0]
        except (CoreAdiError, OSError, ValueError, KeyError, IndexError) as e:
            logger.error(f'Could not synchronize the emulated Mac with Apple: {e}')
            return False
        _headers = None
        logger.info(f'Synchronized the emulated Mac with Apple: {outcome}')
        return outcome == 'revived'
