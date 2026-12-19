import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from measurement_bundle import FILES, sha256, validate_destination, write_bundle


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.sdk = self.root / "sdk"
        self.source.mkdir()
        self.sdk.mkdir()
        self.samples = {}
        for name in FILES:
            path = self.sdk / name
            path.write_bytes(("synthetic test " + name).encode())
            self.samples[name] = path
        self.out = self.root / "result"

    def test_manifest_and_exact_files(self):
        result = write_bundle(self.out, (self.source, self.sdk), self.samples,
                              {"profile": "synthetic"})
        manifest = json.loads((result / "manifest.json").read_text())
        self.assertEqual(set(p.name for p in result.iterdir()), set(FILES) | {"manifest.json"})
        self.assertFalse(manifest["target_execution_verified"])
        for name in FILES:
            self.assertEqual((result / name).read_bytes(), self.samples[name].read_bytes())
            self.assertEqual(manifest["files"][name]["sha256"], sha256(result / name))

    def test_no_overwrite(self):
        self.out.mkdir()
        marker = self.out / "existing"
        marker.write_text("unchanged")
        with self.assertRaises(FileExistsError):
            write_bundle(self.out, (), self.samples, {})
        self.assertEqual(marker.read_text(), "unchanged")

    def test_reject_inside_source_and_sdk(self):
        for root in (self.source, self.sdk):
            with self.assertRaises(ValueError):
                validate_destination(root / "output", (self.source, self.sdk))

    def test_reject_parent_alias(self):
        alias = self.root / "alias"
        alias.symlink_to(self.sdk, target_is_directory=True)
        with self.assertRaises(ValueError):
            validate_destination(alias / "out", (self.sdk,))

    def test_reject_incomplete_and_empty_inputs(self):
        with self.assertRaises(ValueError):
            write_bundle(self.out, (), {}, {})
        self.samples["sleep.elf"].write_bytes(b"")
        with self.assertRaises(ValueError):
            write_bundle(self.out, (), self.samples, {})
        self.assertFalse(self.out.exists())

    def test_invalid_metadata_removes_partial_output(self):
        with self.assertRaises(ValueError):
            write_bundle(self.out, (), self.samples, {"invalid": float("nan")})
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
