#!/usr/bin/env python3
"""Compare repeat current traces for a controlled, neutral board workload."""
import argparse
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import statistics
import sys
from typing import Any

from energy_profile import ProfileSummary, summarize_csv

MIN_REPEATS = 3
DURATION_REL_TOL = 1e-6
STRING_CONDITIONS = (
    "board_id", "workload_id", "clock_profile", "instrument_id",
    "instrument_config", "calibration_id",
)
POSITIVE_CONDITIONS = ("supply_v", "sample_rate_hz", "duration_s", "max_gap_s")
CONDITION_KEYS = set(STRING_CONDITIONS + POSITIVE_CONDITIONS + ("temperature_c",))


@dataclass(frozen=True)
class TraceSummary:
    file: str
    measurements: ProfileSummary


@dataclass(frozen=True)
class GroupSummary:
    traces: list[TraceSummary]
    mean_charge_uah: float
    sample_stdev_charge_uah: float
    min_charge_uah: float
    max_charge_uah: float


@dataclass(frozen=True)
class Comparison:
    conditions: dict[str, Any]
    baseline: GroupSummary
    candidate: GroupSummary
    candidate_minus_baseline_uah: float
    candidate_minus_baseline_percent: float
    observed_charge_ranges_overlap: bool
    interpretation: str = (
        "Declared conditions and measured durations matched; repeat spread is not "
        "a confidence interval or calibrated uncertainty. This describes measured "
        "charge only, not battery life or statistical significance."
    )


def require_keys(obj, keys: set[str], context: str):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError(f"{context}: expected exactly {', '.join(sorted(keys))}")


def parse_conditions(obj) -> dict[str, Any]:
    require_keys(obj, CONDITION_KEYS, "conditions")
    normalized = {}
    for key in STRING_CONDITIONS:
        value = obj[key]
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ValueError(f"conditions: {key} must be a nonempty string without surrounding whitespace")
        normalized[key] = value
    for key in POSITIVE_CONDITIONS + ("temperature_c",):
        value = obj[key]
        try:
            if type(value) not in (int, float):
                raise ValueError()
            value = float(value)
            if not math.isfinite(value) or (key in POSITIVE_CONDITIONS and value <= 0):
                raise ValueError()
        except (OverflowError, ValueError):
            raise ValueError(f"conditions: invalid numeric {key}") from None
        normalized[key] = value
    if normalized["max_gap_s"] > normalized["duration_s"]:
        raise ValueError("conditions: max_gap_s must not exceed duration_s")
    return normalized


def summarize_group(traces: list[TraceSummary]) -> GroupSummary:
    charges = [trace.measurements.charge_uah for trace in traces]
    try:
        mean = statistics.mean(charges)
        spread = statistics.stdev(charges)
    except (OverflowError, statistics.StatisticsError):
        raise ValueError("repeat statistics overflow or are undefined") from None
    if not math.isfinite(mean) or not math.isfinite(spread):
        raise ValueError("repeat statistics must be finite")
    return GroupSummary(traces, mean, spread, min(charges), max(charges))


def compare_manifest(manifest, directory: Path) -> Comparison:
    """Compare equal-duration, repeated traces with matching declared conditions.

    Manifest-relative CSV files must resolve inside directory. No duplicate
    paths or hard-linked files are accepted. Conditions are checked for exact
    equality; these declarations are not independently validated by a meter.
    """
    require_keys(manifest, {"baseline", "candidate"}, "manifest")
    directory = directory.resolve(strict=True)
    conditions = None
    seen_files = set()
    groups = {}
    for name in ("baseline", "candidate"):
        entries = manifest[name]
        if not isinstance(entries, list) or len(entries) < MIN_REPEATS:
            raise ValueError(f"{name}: require at least {MIN_REPEATS} independent repeat traces")
        traces = []
        for index, entry in enumerate(entries, start=1):
            context = f"{name} repeat {index}"
            require_keys(entry, {"file", "conditions"}, context)
            metadata = parse_conditions(entry["conditions"])
            if conditions is None:
                conditions = metadata
            elif metadata != conditions:
                fields = sorted(key for key in CONDITION_KEYS if metadata[key] != conditions[key])
                raise ValueError(f"{context}: mismatched conditions: {', '.join(fields)}")
            filename = entry["file"]
            if not isinstance(filename, str) or not filename or "\x00" in filename:
                raise ValueError(f"{context}: invalid file name")
            relative = Path(filename)
            if relative.is_absolute():
                raise ValueError(f"{context}: CSV file must be manifest-relative")
            path = (directory / relative).resolve(strict=True)
            if not path.is_relative_to(directory) or not path.is_file():
                raise ValueError(f"{context}: CSV file must resolve to a file inside the manifest directory")
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                # Check the opened file, not just its path, to detect hard links.
                stat = os.fstat(stream.fileno())
                identity = (stat.st_dev, stat.st_ino)
                if identity in seen_files:
                    raise ValueError(f"{context}: repeat uses the same file")
                seen_files.add(identity)
                summary = summarize_csv(stream, metadata["max_gap_s"])
            # Compare identical observation windows, not normalized runs of
            # different length. Allow only 1 ppm floating/export tolerance.
            if not math.isclose(summary.duration_s, metadata["duration_s"],
                                rel_tol=DURATION_REL_TOL, abs_tol=0.0):
                raise ValueError(f"{context}: measured duration does not match declared duration")
            traces.append(TraceSummary(filename, summary))
        groups[name] = summarize_group(traces)

    baseline = groups["baseline"]
    candidate = groups["candidate"]
    if baseline.mean_charge_uah <= 0:
        raise ValueError("baseline mean charge must be positive for a relative comparison")
    delta = candidate.mean_charge_uah - baseline.mean_charge_uah
    percent = delta / baseline.mean_charge_uah * 100
    if not math.isfinite(percent):
        raise ValueError("relative charge difference overflows")
    ranges_overlap = not (candidate.max_charge_uah < baseline.min_charge_uah or
                          baseline.max_charge_uah < candidate.min_charge_uah)
    assert conditions is not None
    return Comparison(conditions, baseline, candidate, delta, percent, ranges_overlap)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = value
    return result


def reject_nonfinite_constant(token):
    raise ValueError(f"invalid JSON number {token}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON file describing matched baseline and candidate repeats")
    args = parser.parse_args(argv)
    try:
        with args.manifest.open("r", encoding="utf-8-sig") as stream:
            manifest = json.load(stream, object_pairs_hook=unique_keys,
                                 parse_constant=reject_nonfinite_constant)
        result = compare_manifest(manifest, args.manifest.resolve().parent)
        print(json.dumps(asdict(result), indent=2, allow_nan=False))
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"Invalid comparison: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
