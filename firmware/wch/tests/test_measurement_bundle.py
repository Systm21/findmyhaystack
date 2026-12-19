import io
from contextlib import redirect_stdout, redirect_stderr
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from measurement_bundle import FILES, sha256, validate_destination, write_bundle, verify_bundle, main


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


    def make_bundle(self):
        return write_bundle(self.out, (), self.samples, {"profile": "ch592-reference"})

    def test_verify_correct_profile(self):
        self.make_bundle()
        result = verify_bundle(self.out, "ch592-reference")
        self.assertFalse(result["target_execution_verified"])
        with self.assertRaisesRegex(ValueError, "profile"):
            verify_bundle(self.out, "ch583-reference")

    def test_verify_detects_same_size_corruption(self):
        self.make_bundle()
        path = self.out / "sleep.elf"
        path.write_bytes(b"X" * path.stat().st_size)
        with self.assertRaisesRegex(ValueError, "integrity mismatch"):
            verify_bundle(self.out, "ch592-reference")

    def test_verify_rejects_missing_extra_and_linked_entries(self):
        self.make_bundle()
        path = self.out / "active.map"
        path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            verify_bundle(self.out, "ch592-reference")
        path.symlink_to(self.samples["active.map"])
        with self.assertRaisesRegex(ValueError, "regular files"):
            verify_bundle(self.out, "ch592-reference")
        path.unlink()
        path.write_bytes(self.samples["active.map"].read_bytes())
        (self.out / "other.bin").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "unexpected entries"):
            verify_bundle(self.out, "ch592-reference")

    def test_verify_rejects_false_claim_and_duplicate_keys(self):
        self.make_bundle()
        path = self.out / "manifest.json"
        original = path.read_text()
        manifest = json.loads(original)
        manifest["target_execution_verified"] = True
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "verification claim"):
            verify_bundle(self.out, "ch592-reference")
        path.write_text(original.replace('"format":', '"format":"duplicate", "format":', 1))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            verify_bundle(self.out, "ch592-reference")

    def test_verify_cli(self):
        self.make_bundle()
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(main([str(self.out), "--expected-profile", "ch592-reference"]), 0)
        self.assertIn("not a signature", stdout.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.out), "--expected-profile", "ch583-reference"]), 2)


if __name__ == "__main__":
    unittest.main()
