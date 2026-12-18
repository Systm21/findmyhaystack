"""Numerical and input validation tests for offline power-profile analysis."""
import io
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from energy_profile import summarize_csv


class EnergyProfileTests(unittest.TestCase):
    def summarize(self, csv_text, max_gap_s=3600):
        return summarize_csv(io.StringIO(csv_text), max_gap_s=max_gap_s)

    def test_constant_current_and_nonzero_time_origin(self):
        result = self.summarize(
            "time_s,current_ua\n123,7.5\n1923,7.5\n3723,7.5\n"
        )
        self.assertEqual(result.samples, 3)
        self.assertAlmostEqual(result.duration_s, 3600)
        self.assertAlmostEqual(result.charge_uah, 7.5)
        self.assertAlmostEqual(result.mean_ua, 7.5)
        self.assertAlmostEqual(result.sample_peak_ua, 7.5)
        self.assertAlmostEqual(result.max_observed_gap_s, 1800)

    def test_irregular_sampling_uses_trapezoids_not_sample_average(self):
        result = self.summarize(
            "time_s,current_ua\n100,10\n102,30\n108,10\n109,50\n",
            max_gap_s=6,
        )
        # Independent calculation:
        # (10 + 30)/2 * 2 + (30 + 10)/2 * 6 + (10 + 50)/2 * 1
        # = 190 uA*s over 9 seconds. Arithmetic mean of samples = 25 uA.
        self.assertEqual(result.samples, 4)
        self.assertAlmostEqual(result.duration_s, 9)
        self.assertAlmostEqual(result.charge_uah, 190 / 3600)
        self.assertAlmostEqual(result.mean_ua, 190 / 9)
        self.assertAlmostEqual(result.sample_peak_ua, 50)
        self.assertAlmostEqual(result.max_observed_gap_s, 6)

    def test_two_samples_zero_current_and_gap_equal_to_limit(self):
        result = self.summarize(
            "time_s,current_ua\n0,0\n2.5,0\n",
            max_gap_s=2.5,
        )
        self.assertEqual(result.samples, 2)
        self.assertEqual(result.duration_s, 2.5)
        self.assertEqual(result.mean_ua, 0)
        self.assertEqual(result.charge_uah, 0)
        self.assertEqual(result.sample_peak_ua, 0)
        self.assertEqual(result.max_observed_gap_s, 2.5)

    def test_valid_scientific_notation_and_crlf(self):
        result = self.summarize(
            "time_s,current_ua\r\n0,1e2\r\n1e-1,2.0e2\r\n",
            max_gap_s=1,
        )
        self.assertAlmostEqual(result.mean_ua, 150)
        self.assertAlmostEqual(result.charge_uah, 15 / 3600)
        self.assertEqual(result.sample_peak_ua, 200)

    def test_does_not_bridge_long_sampling_gaps(self):
        with self.assertRaises(ValueError):
            self.summarize(
                "time_s,current_ua\n0,1\n0.1,2\n2.2,1\n",
                max_gap_s=2,
            )

    def test_invalid_headers_and_row_counts(self):
        cases = {
            "empty_file": "",
            "header_only": "time_s,current_ua\n",
            "one_sample": "time_s,current_ua\n0,1\n",
            "missing_header": "0,1\n1,2\n",
            "swapped_columns": "current_ua,time_s\n0,1\n1,2\n",
            "wrong_current_unit": "time_s,current_ma\n0,1\n1,2\n",
            "wrong_time_unit": "time_ms,current_ua\n0,1\n1,2\n",
            "extra_header": "time_s,current_ua,voltage_v\n0,1,3\n1,2,3\n",
            "missing_column": "time_s,current_ua\n0,1\n1\n",
            "extra_column": "time_s,current_ua\n0,1\n1,2,3\n",
            "blank_row": "time_s,current_ua\n0,1\n\n1,2\n",
            "unterminated_quote": 'time_s,current_ua\n0,1\n1,"2',
        }
        for name, csv_text in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.summarize(csv_text)

    def test_invalid_samples(self):
        cases = {
            "negative_time": "-1,1\n1,2",
            "negative_current": "0,1\n1,-1",
            "duplicate_time": "1,1\n1,2",
            "decreasing_time": "2,1\n1,2",
            "nan_time": "0,1\nNaN,2",
            "nan_current": "0,1\n1,NaN",
            "infinite_time": "0,1\nInfinity,2",
            "infinite_current": "0,1\n1,-inf",
            "numeric_overflow_time": "0,1\n1e309,2",
            "numeric_overflow_current": "0,1\n1,1e309",
            "missing_time": "0,1\n,2",
            "missing_current": "0,1\n1,",
            "nonnumeric_time": "0,1\nabc,2",
            "nonnumeric_current": "0,1\n1,abc",
        }
        for name, rows in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.summarize("time_s,current_ua\n" + rows + "\n")

    def test_invalid_maximum_gap(self):
        for invalid_gap in (0, -0.5, math.nan, math.inf, -math.inf):
            with self.subTest(invalid_gap=invalid_gap), self.assertRaises(ValueError):
                self.summarize(
                    "time_s,current_ua\n0,1\n1,2\n",
                    max_gap_s=invalid_gap,
                )

    def test_unrepresentable_integrated_charge_rejected(self):
        # Both raw values and interval are finite; the true charge in uAh
        # nevertheless exceeds finite IEEE-754 binary64 representation.
        with self.assertRaises(ValueError):
            self.summarize(
                "time_s,current_ua\n0,1e308\n1e308,1e308\n",
                max_gap_s=1e308,
            )


if __name__ == "__main__":
    unittest.main()
