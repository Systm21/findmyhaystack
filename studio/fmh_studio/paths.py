"""Where FindMyHaystack Studio finds its resources and keeps its data (Windows, macOS, Linux)."""
import os
import shutil
import sys

APP_NAME = 'FindMyHaystack Studio'

# studio/fmh_studio/paths.py -> repository root
_STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_DIR = os.path.dirname(_STUDIO_DIR)
FROZEN = getattr(sys, 'frozen', False)


def resource_dir():
    """Folder with the bundled resources (PyInstaller) or the studio folder when run from source."""
    return getattr(sys, '_MEIPASS', _STUDIO_DIR)


def ui_dir():
    return os.path.join(resource_dir(), 'ui')


def endpoint_dir():
    bundled = os.path.join(resource_dir(), 'endpoint')
    return bundled if os.path.isdir(bundled) else os.path.join(REPO_DIR, 'endpoint')


def data_dir():
    """Per-user folder for tags and the Google login."""
    if sys.platform == 'win32':
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
        path = os.path.join(base, APP_NAME)
    elif sys.platform == 'darwin':
        path = os.path.expanduser(f'~/Library/Application Support/{APP_NAME}')
    else:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        path = os.path.join(base, 'findmyhaystack-studio')
    os.makedirs(path, exist_ok=True)
    return path


def firmware_file(name):
    """Bundled firmware (e.g. 'nrf51_firmware.bin' or 'esp32/firmware.bin'), None if missing."""
    for folder in (os.path.join(resource_dir(), 'firmware'),
                   os.path.join(_STUDIO_DIR, 'firmware'),
                   os.path.join(REPO_DIR, 'firmware', 'nrf5x', 'compiled')):
        path = os.path.join(folder, *name.split('/'))
        if os.path.isfile(path):
            return path
    return None


def openocd_executable():
    exe = 'openocd.exe' if sys.platform == 'win32' else 'openocd'
    bundled = os.path.join(resource_dir(), 'openocd', 'bin', exe)
    if os.path.isfile(bundled):
        return bundled
    return shutil.which('openocd')
