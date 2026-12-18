import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location(
    "check_blinky", Path(__file__).resolve().parents[1] / "check_blinky.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture(kind, machine=40, entry=module.CODE_MIN + 1):
    data = bytearray(52)
    data[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<HHII", data, 16, kind, machine, 1, entry)
    return data


class HeaderTests(unittest.TestCase):
    def test_object_and_executable(self):
        module.check_elf_header(fixture(1), False)
        module.check_elf_header(fixture(2), True)

    def test_invalid_headers(self):
        for data in (b"", fixture(1, 243), fixture(2), fixture(1, 40)[:24]):
            with self.assertRaises(ValueError):
                module.check_elf_header(data, False)

    def test_entry_out_of_range(self):
        for address in (0, module.CODE_MIN - 2, module.CODE_END):
            with self.assertRaises(ValueError):
                module.check_elf_header(fixture(2, entry=address), True)


if __name__ == "__main__":
    unittest.main()
