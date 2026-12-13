"""Google Find Hub account of the Studio: login, registering DIY tags, secrets for the endpoint."""
import os
import shutil
import sys
import threading

from . import paths

_lock = threading.RLock()
_service = None


def secrets_file():
    return os.path.join(paths.data_dir(), 'google_secrets.json')


def _get_service():
    """The endpoint's GoogleFindMyService, set up for interactive use (Chrome login allowed)."""
    global _service
    with _lock:
        if _service is None:
            endpoint = paths.endpoint_dir()
            if endpoint not in sys.path:
                sys.path.insert(0, endpoint)
            import google_service
            google_service.prepare_environment(secrets_file(), headless=False)
            os.environ['GOOGLE_FINDMY_NO_PROMPT'] = '1'  # the Studio asks before Chrome opens
            _service = google_service.GoogleFindMyService(
                secrets_file(), os.path.join(paths.data_dir(), 'google_history.json'), poll_minutes=0)
        return _service


def status():
    service = _get_service()
    configured = service.is_configured()
    account = None
    if configured:
        from Auth.token_cache import get_cached_value
        account = get_cached_value('username')
    return {'signedIn': configured, 'account': account}


def login():
    """Opens Chrome for the Google login and the Android screen lock PIN (blocking, run in a thread)."""
    service = _get_service()
    devices = service.list_devices(force=True)
    from SpotApi.GetEidInfoForE2eeDevices.get_owner_key import get_owner_key
    get_owner_key()  # unlocks the end-to-end keys now (second Chrome window)
    return devices


def devices():
    return _get_service().list_devices(force=True)


def register(name, rolling):
    return _get_service().register_custom_tracker(name, rolling=rolling)


def logout():
    with _lock:
        if os.path.exists(secrets_file()):
            os.remove(secrets_file())


def export_secrets(target):
    shutil.copyfile(secrets_file(), target)
