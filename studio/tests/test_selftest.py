"""Exercise the startup/bridge deadlines without a desktop or WebView2."""
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmh_studio.selftest import RenderTimeout, StartupTimeout, wait_for_ui


class FakeClock:
    now = 0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeWindow:
    def __init__(self, clock, ready_after, states):
        self.clock = clock
        self.ready_after = ready_after
        self.states = iter(states)
        self.calls = 0
        self.events = SimpleNamespace(loaded=SimpleNamespace(wait=self.wait))

    def wait(self, timeout):
        self.clock.sleep(min(timeout, self.ready_after))
        return self.ready_after <= timeout

    def evaluate_js(self, script):
        assert self.clock.now >= self.ready_after
        self.calls += 1
        return json.dumps(next(self.states, {}))


class SelfTest(unittest.TestCase):
    def run_probe(self, window, clock):
        return wait_for_ui(window, startup_timeout=75, render_timeout=3,
                           monotonic=clock.monotonic, sleep=clock.sleep)

    def test_slow_start_still_requires_bridge_render(self):
        clock = FakeClock()
        ready = {'brand': 'FindMyHaystack', 'view': 'Home', 'version': 'Version 1'}
        window = FakeWindow(clock, 40, [{}, ready])
        self.assertEqual(self.run_probe(window, clock), ready)
        self.assertEqual(window.calls, 2)
        self.assertEqual(clock.now, 40.5)

    def test_never_loaded_is_distinct_timeout(self):
        clock = FakeClock()
        window = FakeWindow(clock, 100, [])
        with self.assertRaises(StartupTimeout):
            self.run_probe(window, clock)
        self.assertEqual(window.calls, 0)
        self.assertEqual(clock.now, 75)

    def test_missing_bridge_data_is_not_startup_timeout(self):
        clock = FakeClock()
        window = FakeWindow(clock, 1, [{'brand': 'FindMyHaystack', 'version': 'Version 1'}])
        with self.assertRaises(RenderTimeout):
            self.run_probe(window, clock)
        self.assertEqual(clock.now, 4)

    def test_js_exception_is_not_hidden(self):
        clock = FakeClock()
        window = FakeWindow(clock, 1, [])
        def fail(_):
            raise ValueError('broken bridge')
        window.evaluate_js = fail
        with self.assertRaisesRegex(ValueError, 'broken bridge'):
            self.run_probe(window, clock)


if __name__ == '__main__':
    unittest.main()
