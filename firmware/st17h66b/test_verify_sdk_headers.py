"""Verifier tests using independent dummy data, never vendor SDK headers."""
from pathlib import Path
import tempfile
import unittest

import verify_sdk_headers as verifier


class VerifyHeadersTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = self.root / "example.h"
        self.data = b"example header\n"
        self.expected = {"example.h": verifier.git_blob_id(self.data)}

    def test_known_git_blob_id(self):
        self.assertEqual(verifier.git_blob_id(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_passes_identical_fixture(self):
        self.fixture.write_bytes(self.data)
        verifier.verify_headers(self.root, self.expected)

    def test_rejects_missing_header(self):
        with self.assertRaisesRegex(ValueError, "missing SDK header"):
            verifier.verify_headers(self.root, self.expected)

    def test_rejects_modified_fixture(self):
        self.fixture.write_bytes(self.data + b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verifier.verify_headers(self.root, self.expected)

    def test_rejects_escape_symlink(self):
        with tempfile.TemporaryDirectory() as external:
            path = Path(external) / "external.h"
            path.write_bytes(self.data)
            self.fixture.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "escapes SDK root"):
                verifier.verify_headers(self.root, self.expected)

    def test_no_link_or_output(self):
        for host in (False, True):
            with self.subTest(host=host):
                command = verifier.compile_command(self.root, "compiler", host)
                self.assertIn("-fsyntax-only", command)
                self.assertNotIn("-o", command)
                self.assertNotIn("-c", command)
                self.assertIn("-m32" if host else "-mcpu=cortex-m0", command)


if __name__ == "__main__":
    unittest.main()
