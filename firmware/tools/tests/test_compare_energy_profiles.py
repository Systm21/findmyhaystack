"""Tests of measured-charge repeat comparison with controlled metadata."""
import copy
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare_energy_profiles import compare_manifest, main


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.conditions = {
            "board_id": "lab-board-A",
            "workload_id": "neutral-lab-sensor",
            "clock_profile": "nominal",
            "instrument_id": "meter-A",
            "instrument_config": "fixed range",
            "calibration_id": "cal-2026",
            "supply_v": 3.0,
            "temperature_c": -5.0,
            "sample_rate_hz": 2,
            "duration_s": 1.0,
            "max_gap_s": 0.5,
        }
        self.manifest = {
            name: [self.make_trace(f"{name}-{i}.csv", current)
                   for i, current in enumerate(currents)]
            for name, currents in (
                ("baseline", [90, 100, 110]),
                ("candidate", [45, 50, 55]),
            )
        }

    def make_trace(self, filename, current, duration=1, origin=0):
        (self.directory / filename).write_text(
            f"time_s,current_ua\n{origin},{current}\n"
            f"{origin + duration / 2},{current}\n{origin + duration},{current}\n",
            encoding="utf-8",
        )
        return {"file": filename, "conditions": copy.deepcopy(self.conditions)}

    def compare(self):
        return compare_manifest(self.manifest, self.directory)

    def test_equal_duration_repeated_traces(self):
        result = self.compare()
        self.assertEqual(len(result.baseline.traces), 3)
        self.assertEqual(len(result.candidate.traces), 3)
        self.assertAlmostEqual(result.baseline.mean_charge_uah, 100 / 3600)
        self.assertAlmostEqual(result.candidate.mean_charge_uah, 50 / 3600)
        self.assertAlmostEqual(result.baseline.sample_stdev_charge_uah, 10 / 3600)
        self.assertAlmostEqual(result.candidate.sample_stdev_charge_uah, 5 / 3600)
        self.assertAlmostEqual(result.candidate.min_charge_uah, 45 / 3600)
        self.assertAlmostEqual(result.baseline.max_charge_uah, 110 / 3600)
        self.assertAlmostEqual(result.candidate_minus_baseline_uah, -50 / 3600)
        self.assertAlmostEqual(result.candidate_minus_baseline_percent, -50)
        self.assertFalse(result.observed_charge_ranges_overlap)
        self.assertIn("not a confidence interval", result.interpretation)
        self.assertEqual(result.conditions["temperature_c"], -5)
        self.assertEqual(result.candidate.traces[0].measurements.samples, 3)

    def test_positive_delta_and_overlap(self):
        self.manifest["candidate"] = [
            self.make_trace(f"new-{i}.csv", v) for i, v in enumerate([110, 120, 130])
        ]
        result = self.compare()
        self.assertAlmostEqual(result.candidate_minus_baseline_percent, 20)
        self.assertTrue(result.observed_charge_ranges_overlap)

    def test_zero_candidate_is_valid_but_zero_baseline_is_not(self):
        for name in ("candidate", "baseline"):
            self.manifest[name] = [
                self.make_trace(f"zero-{name}-{i}.csv", 0) for i in range(3)
            ]
            if name == "candidate":
                self.assertEqual(self.compare().candidate_minus_baseline_percent, -100)
            else:
                with self.assertRaisesRegex(ValueError, "baseline mean"):
                    self.compare()

    def test_actual_different_duration_rejected_even_with_matching_metadata(self):
        self.manifest["candidate"][0] = self.make_trace("short.csv", 40, duration=0.9)
        with self.assertRaisesRegex(ValueError, "duration"):
            self.compare()

    def test_time_origin_does_not_change_charge(self):
        self.manifest["candidate"][0] = self.make_trace("offset.csv", 45, origin=60)
        self.assertAlmostEqual(self.compare().candidate_minus_baseline_percent, -50)

    def test_all_conditions_must_match_within_and_across_groups(self):
        changes = {
            "board_id": "other board", "workload_id": "other workload",
            "clock_profile": "other clock", "instrument_id": "other instrument",
            "instrument_config": "other range", "calibration_id": "other calibration",
            "supply_v": 3.1, "temperature_c": -4.9, "sample_rate_hz": 1.9,
            "duration_s": 1.1, "max_gap_s": 0.6,
        }
        for group in ("baseline", "candidate"):
            for key, value in changes.items():
                with self.subTest(group=group, key=key):
                    target = self.manifest[group][1]["conditions"]
                    original = target[key]
                    try:
                        target[key] = value
                        with self.assertRaisesRegex(ValueError, key):
                            self.compare()
                    finally:
                        target[key] = original

    def test_reject_bad_metadata_values(self):
        cases = {
            "supply_v": [0, -1, math.nan, math.inf, True, "3.0", 10 ** 400],
            "duration_s": [0, -1],
            "max_gap_s": [0, 3],
            "sample_rate_hz": [0, -1],
            "temperature_c": [math.inf, False, "cold"],
            "workload_id": ["", "  ", 1],
        }
        for key, values in cases.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    target = self.manifest["baseline"][0]["conditions"]
                    original = target[key]
                    try:
                        target[key] = value
                        with self.assertRaises(ValueError):
                            self.compare()
                    finally:
                        target[key] = original

    def test_explicit_schema(self):
        invalid = copy.deepcopy(self.manifest)
        invalid["baseline"][0]["conditions"].pop("instrument_id")
        with self.assertRaises(ValueError):
            compare_manifest(invalid, self.directory)
        invalid = copy.deepcopy(self.manifest)
        invalid["baseline"][0]["conditions"]["unknown"] = None
        with self.assertRaises(ValueError):
            compare_manifest(invalid, self.directory)
        invalid = copy.deepcopy(self.manifest)
        invalid["baseline"][0]["extra"] = "value"
        with self.assertRaises(ValueError):
            compare_manifest(invalid, self.directory)
        invalid = copy.deepcopy(self.manifest)
        invalid["extra"] = []
        with self.assertRaises(ValueError):
            compare_manifest(invalid, self.directory)

    def test_requires_independent_repeats(self):
        self.manifest["candidate"].pop()
        with self.assertRaisesRegex(ValueError, "independent repeat"):
            self.compare()

    def test_duplicate_path_rejected(self):
        self.manifest["candidate"][0]["file"] = "baseline-0.csv"
        with self.assertRaisesRegex(ValueError, "same file"):
            self.compare()

    def test_hard_link_rejected(self):
        os.link(self.directory / "baseline-0.csv", self.directory / "hardlink.csv")
        self.manifest["candidate"][0]["file"] = "hardlink.csv"
        with self.assertRaisesRegex(ValueError, "same file"):
            self.compare()

    def test_absolute_paths_rejected(self):
        self.manifest["candidate"][0]["file"] = str(self.directory / "candidate-0.csv")
        with self.assertRaisesRegex(ValueError, "manifest-relative"):
            self.compare()

    def test_symlink_escaping_directory_rejected(self):
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        external = Path(other.name) / "trace.csv"
        external.write_text("time_s,current_ua\n0,1\n1,2\n", encoding="utf-8")
        (self.directory / "external.csv").symlink_to(external)
        self.manifest["candidate"][0]["file"] = "external.csv"
        with self.assertRaisesRegex(ValueError, "inside the manifest directory"):
            self.compare()

    def test_invalid_csv_in_any_repeat_rejected(self):
        (self.directory / "candidate-2.csv").write_text(
            "time_s,current_ua\n0,1\n0.8,2\n1,2\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "gap"):
            self.compare()

    def test_cli_json_success_and_duplicate_key_rejection(self):
        manifest_file = self.directory / "manifest.json"
        manifest_file.write_text(json.dumps(self.manifest), encoding="utf-8")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(main([str(manifest_file)]), 0)
        result = json.loads(stdout.getvalue())
        self.assertAlmostEqual(result["candidate_minus_baseline_percent"], -50)
        manifest_file.write_text('{"baseline":[],"baseline":[],"candidate":[]}', encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main([str(manifest_file)]), 2)
        self.assertIn("duplicate JSON key", stderr.getvalue())

    def test_cli_invalid_json_number_and_missing_csv(self):
        manifest_file = self.directory / "manifest.json"
        manifest_file.write_text('{"baseline":NaN,"candidate":[]}', encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main([str(manifest_file)]), 2)
        self.assertIn("invalid JSON number", stderr.getvalue())
        self.manifest["candidate"][0]["file"] = "missing.csv"
        manifest_file.write_text(json.dumps(self.manifest), encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(manifest_file)]), 2)


if __name__ == "__main__":
    unittest.main()
