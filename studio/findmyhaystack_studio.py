#!/usr/bin/env python3
"""
FindMyHaystack Studio – sets up DIY trackers for Apple Find My and Google Find Hub.

    pip install -r studio/requirements.txt
    python studio/findmyhaystack_studio.py            # --debug opens the web inspector

The Windows build (FindMyHaystackStudio.exe) is made by GitHub Actions with PyInstaller.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# undetected-chromedriver (Google login) still imports distutils, which Python 3.12+ only has through
# setuptools. Source installs get it from setuptools' import hook, frozen builds need this alias.
try:
    import distutils.version  # noqa: F401
except ImportError:
    import setuptools._distutils as _distutils
    import setuptools._distutils.version  # noqa: F401
    sys.modules['distutils'] = _distutils
    sys.modules['distutils.version'] = _distutils.version

# The windowed app has no console. Code that still asks for 'Enter' must not fail with "lost sys.stdin".
if sys.stdin is None:
    import builtins

    def _no_console_input(prompt=''):
        print(prompt)
        return ''

    builtins.input = _no_console_input

# Modules the Google login and flashing need at runtime; --selftest checks that they load
RUNTIME_MODULES = ['undetected_chromedriver', 'selenium.webdriver', 'chrome_driver', 'Auth.auth_flow',
                   'KeyBackup.shared_key_flow', 'NovaApi.ListDevices.nbe_list_devices',
                   'SpotApi.GetEidInfoForE2eeDevices.get_owner_key', 'esptool', 'serial.tools.list_ports',
                   'patch_firmware']

import webview  # noqa: E402

from fmh_studio import paths  # noqa: E402
from fmh_studio.api import Api  # noqa: E402
from fmh_studio.selftest import StartupTimeout, RenderTimeout, wait_for_ui  # noqa: E402


def _selftest(window, report):
    """--selftest: waits until the UI has rendered through the Python bridge, reports, closes."""
    result = {'ok': False, 'imports': {}}
    try:
        imports = _check_imports()
        result['imports'] = imports
        if not all(v == 'ok' for v in imports.values()):
            result.update(error_code='RUNTIME_IMPORT', error='Runtime import check failed')
        else:
            state = wait_for_ui(window)
            result.update(state, ok=True)
    except StartupTimeout as e:
        result.update(error_code='WINDOW_STARTUP_TIMEOUT', error=str(e))
    except RenderTimeout as e:
        result.update(error_code='UI_RENDER_TIMEOUT', error=str(e))
    except Exception as e:
        result.update(error_code='SELFTEST_EXCEPTION', error=f'{type(e).__name__}: {e}')
    result['window_shown'] = window.events.shown.is_set()
    result['window_loaded'] = window.events.loaded.is_set()
    with open(report, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1)
    # Only the explicitly requested test process may be terminated if there
    # is no usable window to close. The report has already been flushed.
    if not result['window_shown']:
        os._exit(1)
    window.destroy()


def _check_imports():
    import importlib
    from fmh_studio import google, flasher
    google._get_service()  # puts the Google code on the path like a real login does
    flasher._patcher()
    results = {}
    for name in RUNTIME_MODULES:
        try:
            importlib.import_module(name)
            results[name] = 'ok'
        except Exception as e:
            results[name] = f'{e.__class__.__name__}: {e}'
    try:
        input('[selftest] console prompt')  # must not fail without a console ("lost sys.stdin")
        results['console prompt'] = 'ok'
    except BaseException as e:
        results['console prompt'] = f'{e.__class__.__name__}: {e}'
    return results


def main():
    api = Api()
    window = webview.create_window(
        paths.APP_NAME,
        url=os.path.join(paths.ui_dir(), 'index.html'),
        js_api=api,
        width=1120,
        height=780,
        min_size=(900, 620),
        background_color='#F2F2F7',
    )
    api._window = window
    func, args = None, ()
    if '--selftest' in sys.argv:
        func, args = _selftest, (window, sys.argv[sys.argv.index('--selftest') + 1])
    webview.start(func, args, debug='--debug' in sys.argv, private_mode=True, http_server=True)


if __name__ == '__main__':
    main()
