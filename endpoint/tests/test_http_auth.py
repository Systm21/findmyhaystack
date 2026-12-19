"""Synthetic request and config tests; no server or network needed."""
import base64
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from http_auth import authenticate_header
from mh_config import load_config


def basic(value):
    return 'Basic ' + base64.b64encode(value.encode('utf-8')).decode('ascii')


class BasicAuthTests(unittest.TestCase):
    def test_existing_unconfigured_mode(self):
        self.assertTrue(authenticate_header(None, None, None))
        self.assertTrue(authenticate_header(None, '', ''))

    def test_correct_including_unicode_and_colon_password(self):
        self.assertTrue(authenticate_header(basic('name:secret'), 'name', 'secret'))
        self.assertTrue(authenticate_header(basic('üser:a:b'), 'üser', 'a:b'))

    def test_rejects_bad_headers_without_exception(self):
        for value in (None, '', 'Basic', 'Bearer abc', 'Basic !!!',
                      'Basic /w==', basic('no-colon'), 'Basic abc def',
                      basic('name:wrong'), basic('other:secret')):
            with self.subTest(value=value):
                self.assertFalse(authenticate_header(value, 'name', 'secret'))

    def test_partial_configuration_fails_closed(self):
        for user, password in (('name', ''), ('', 'secret'), (None, 'secret')):
            self.assertFalse(authenticate_header(basic('name:secret'), user, password))


class ConfigTests(unittest.TestCase):
    def test_optional_missing_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_config(Path(tmp) / 'config.ini').sections(), [])

    def test_valid_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.ini'
            path.write_text('[Settings]\nendpoint_user = example\nendpoint_pass = secret\n')
            settings = load_config(path)
            self.assertEqual(settings.get('Settings', 'endpoint_user'), 'example')

    def test_malformed_config_does_not_expose_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.ini'
            path.write_text('secret=synthetic-secret')
            with self.assertRaises(RuntimeError) as err:
                load_config(path)
            self.assertNotIn('synthetic-secret', str(err.exception))

    def test_inaccessible_config_fails_closed(self):
        with patch('builtins.open', side_effect=PermissionError()):
            with self.assertRaises(RuntimeError):
                load_config('config.ini')


if __name__ == '__main__':
    unittest.main()
