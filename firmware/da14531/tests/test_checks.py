"""Tests for validators without a proprietary SDK or cross compiler."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from check_arm_baseline import validate_attributes, validate_header
from check_local_sdk import DOCUMENTED_EXAMPLES, EXAMPLE_ROOT, inspect, verify_archive

ATTRS = "  Tag_CPU_arch: v6S-M\n  Tag_THUMB_ISA_use: Thumb-1\n"


def header(file_type=1, machine=40, flags=0x05000000):
    data = bytearray(52)
    data[:6] = b"\x7fELF\x01\x01"
    struct.pack_into("<HH", data, 16, file_type, machine)
    struct.pack_into("<I", data, 36, flags)
    return data


class CheckTests(unittest.TestCase):
    def test_elf(self):
        validate_header(header())
        for data in (b"\x7fELF", header(file_type=2), header(machine=243), header(flags=0)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_header(data)

    def test_attributes(self):
        validate_attributes(ATTRS)
        validate_attributes(ATTRS.replace("v6S-M", "v6-M"))
        for data in ("", ATTRS.replace("v6S-M", "v7E-M"),
                     ATTRS.replace("Thumb-1", "Thumb-2"),
                     ATTRS + "  Tag_ABI_VFP_args: VFP registers\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_attributes(data)

    def test_example_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in DOCUMENTED_EXAMPLES:
                example = root / EXAMPLE_ROOT / name / "Keil_5"
                example.mkdir(parents=True)
                (example / "example.uvprojx").touch()
            self.assertEqual(len(inspect(root)), len(DOCUMENTED_EXAMPLES))
            (example / "example.uvprojx").unlink()
            with self.assertRaises(ValueError):
                inspect(root)

    def test_archive_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.zip"
            path.write_bytes(b"synthetic test only")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(verify_archive(path, digest), digest)
            for wrong in ("bad", "0" * 64):
                with self.assertRaises(ValueError):
                    verify_archive(path, wrong)


if __name__ == "__main__":
    unittest.main()
