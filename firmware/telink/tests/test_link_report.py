import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_link_report import validate, parse_report, REQUIRED, END, BASE


def sample():
    return {
        "__start": 0, "__LOAD_FLASH": 1, "__LOAD_RAM": 0, "__LOAD_DUT": 0,
        "__SRAM_SIZE": END, "_ramcode_size_align_256_": 0x100,
        "_rstored_": 0x1000, "_bin_size_": 0x1100,
        "_retention_data_start_": BASE+0xa00, "_retention_data_end_": BASE+0xa10,
        "_start_data_": BASE+0xa10, "_end_data_": BASE+0xb00,
        "_start_bss_": BASE+0xb00, "_end_bss_": BASE+0xc00,
        "_retention_use_size_div_16_": 0xa1,
    }


def report(v):
    return ["FMH_B85_SYMBOLS_BEGIN", *(f"{value:08x} A {key}" for key, value in v.items()),
            "FMH_B85_SYMBOLS_END"]


class LinkReportTest(unittest.TestCase):
    def test_valid(self):
        v = parse_report(report(sample()))
        self.assertEqual(set(v), REQUIRED)
        self.assertEqual(validate(v)["linked_ram_span_through_bss_bytes"], 0xc00)

    def test_missing_and_duplicate(self):
        r = report(sample())
        for broken in (r[:-1], r[1:], r[:2]+r[1:], r[:2]+r[3:]):
            with self.assertRaises(ValueError):
                parse_report(broken)

    def test_inconsistent_symbols(self):
        for key, value in {
            "__LOAD_FLASH": 0, "__SRAM_SIZE": END+0x100,
            "_ramcode_size_align_256_": 0x101, "_rstored_": 1,
            "_retention_data_start_": BASE+0x900,
            "_end_data_": BASE+0xd00, "_start_bss_": BASE+0xb04,
            "_end_bss_": END-600, "_retention_use_size_div_16_": 2048,
            "_bin_size_": 1,
        }.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                v = sample()
                v[key] = value
                validate(v)


if __name__ == "__main__":
    unittest.main()
