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
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import webview  # noqa: E402

from fmh_studio import paths  # noqa: E402
from fmh_studio.api import Api  # noqa: E402


def _selftest(window, report):
    """--selftest: waits until the UI has rendered through the Python bridge, reports, closes."""
    result = {'ok': False}
    try:
        for _ in range(60):
            time.sleep(0.5)
            state = window.evaluate_js(
                "JSON.stringify({brand: document.querySelector('.brand-name')?.textContent,"
                " view: document.querySelector('.page-title, .hero h1')?.textContent,"
                " version: document.getElementById('version')?.textContent})")
            state = json.loads(state) if state else {}
            if state.get('version'):
                result = {'ok': True, **state}
                break
    except Exception as e:
        result = {'ok': False, 'error': str(e)}
    with open(report, 'w', encoding='utf-8') as f:
        json.dump(result, f)
    window.destroy()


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
