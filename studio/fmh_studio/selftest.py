"""Bounded UI readiness checks, separately testable without pywebview."""
import json
import time


class StartupTimeout(TimeoutError):
    """The webview did not signal that the page loaded."""


class RenderTimeout(TimeoutError):
    """The page loaded, but the application did not render bridge data."""


def wait_for_ui(window, *, startup_timeout=75, render_timeout=30,
                monotonic=time.monotonic, sleep=time.sleep):
    # evaluate_js itself has a shorter internal startup deadline. Wait on the
    # documented event first, rather than starting the JS probe too early.
    if not window.events.loaded.wait(startup_timeout):
        raise StartupTimeout(f'Window loaded event missing after {startup_timeout}s')

    deadline = monotonic() + render_timeout
    while True:
        raw = window.evaluate_js(
            "JSON.stringify({brand: document.querySelector('.brand-name')?.textContent,"
            " view: document.querySelector('.page-title, .hero h1')?.textContent,"
            " version: document.getElementById('version')?.textContent})")
        state = json.loads(raw) if raw else {}
        if all(isinstance(state.get(key), str) and state[key].strip()
               for key in ('brand', 'view', 'version')):
            return state
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RenderTimeout(f'UI did not render bridge data within {render_timeout}s')
        sleep(min(0.5, remaining))
