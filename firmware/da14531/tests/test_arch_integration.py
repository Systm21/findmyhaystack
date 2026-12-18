"""Validation tests for the generic architecture link fixture, no real ELF firmware."""
import struct
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_arch_integration as probe


def synthetic_elf(**overrides):
    spec = dict(kind=2, machine=40, flags=0x05000000,
                entry=probe.FIXTURE_START | 1, phnum=1, tag=1, offset=84,
                base=probe.FIXTURE_START, paddr=probe.FIXTURE_START,
                filesize=4, memsize=4, access=5)
    spec.update(overrides)
    ident = b"\x7fELF\x01\x01\x01" + b"\0" * 9
    header = struct.pack("<HHIIIIIHHHHHH", spec["kind"], spec["machine"], 1,
                         spec["entry"], 52, 0, spec["flags"], 52, 32, spec["phnum"], 0, 0, 0)
    segment = struct.pack("<IIIIIIII", spec["tag"], spec["offset"], spec["base"],
                          spec["paddr"], spec["filesize"], spec["memsize"], spec["access"], 4)
    return ident + header + segment + b"\0" * 4


class IntegrationCheckTests(unittest.TestCase):
    def test_synthetic_fixture(self):
        probe.validate_fixture_elf(synthetic_elf())

    def test_invalid_fixtures(self):
        for changed in (
            dict(kind=1), dict(machine=62), dict(flags=0), dict(entry=probe.FIXTURE_START),
            dict(entry=(probe.FIXTURE_END | 1)), dict(phnum=2), dict(tag=0),
            dict(base=0), dict(paddr=1), dict(access=7), dict(offset=90),
            dict(filesize=8), dict(memsize=8), dict(filesize=0, memsize=0),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                probe.validate_fixture_elf(synthetic_elf(**changed))
        with self.assertRaises(ValueError):
            probe.validate_fixture_elf(b"ELF")

    def test_arch_metadata(self):
        attributes = "Tag_CPU_arch: v6S-M\nTag_THUMB_ISA_use: Thumb-1\n"
        symbols = "  0: 00000000 0 NOTYPE LOCAL DEFAULT UND\n"
        probe.validate_arm_metadata(attributes, symbols)
        with self.assertRaises(ValueError):
            probe.validate_arm_metadata(attributes.replace("v6S-M", "v7"), symbols)
        with self.assertRaises(ValueError):
            probe.validate_arm_metadata(attributes.replace("Thumb-1", "Thumb-2"), symbols)
        with self.assertRaises(ValueError):
            probe.validate_arm_metadata(attributes + "Tag_ABI_VFP_args: VFP registers\n", symbols)
        with self.assertRaises(ValueError):
            probe.validate_arm_metadata(attributes, symbols + "  1: x GLOBAL UND missing\n")


if __name__ == "__main__":
    unittest.main()
