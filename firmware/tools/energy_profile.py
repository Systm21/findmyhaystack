#!/usr/bin/env python3
"""Integrate measured current over time from a normalized CSV trace.

This is generic measurement tooling, not a radio scheduler or a battery-life
prediction. The input must be exported by a calibrated instrument.
"""
import argparse
import csv
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import sys
from typing import TextIO


@dataclass(frozen=True)
class ProfileSummary:
    duration_s: float
    charge_uah: float
    mean_ua: float
    sample_peak_ua: float
    samples: int
    max_observed_gap_s: float


def summarize_csv(stream: TextIO, max_gap_s: float) -> ProfileSummary:
    """Integrate adjacent measured samples using linear interpolation.

    A positive, finite gap limit is required; any duplicate, out-of-order,
    missing or invalid record rejects the trace. Time/current must be
    finite nonnegative numbers. The integrator uses compensated summation
    and constant memory; it does not smooth or invent unmeasured samples.
    """
    try:
        valid_gap = math.isfinite(max_gap_s) and max_gap_s > 0
    except (TypeError, ValueError, OverflowError):
        valid_gap = False
    if not valid_gap:
        raise ValueError("max_gap_s must be positive and finite")

    reader = csv.reader(stream, strict=True)
    count = 0
    first_time = previous_time = previous_current = 0.0
    peak = largest_gap = total_charge_uas = compensation = 0.0
    try:
        header = next(reader, None)
        if header != ["time_s", "current_ua"]:
            raise ValueError("expected exact CSV header time_s,current_ua")
        for row in reader:
            if len(row) != 2:
                raise ValueError(f"line {reader.line_num}: expected exactly two fields")
            try:
                timestamp, current = (float(field) for field in row)
            except ValueError as exc:
                raise ValueError(f"line {reader.line_num}: invalid numeric value") from exc
            if (not math.isfinite(timestamp) or not math.isfinite(current) or
                    timestamp < 0 or current < 0):
                raise ValueError(f"line {reader.line_num}: values must be finite and nonnegative")
            if count == 0:
                first_time = timestamp
            else:
                dt = timestamp - previous_time
                if dt <= 0 or dt > max_gap_s:
                    raise ValueError(f"line {reader.line_num}: invalid time step or gap exceeds limit")
                largest_gap = max(largest_gap, dt)
                # Average the endpoints without overflowing their sum.
                increment = (previous_current * 0.5 + current * 0.5) * dt
                if not math.isfinite(increment):
                    raise ValueError(f"line {reader.line_num}: charge integral overflows")
                # Kahan accumulation limits error over long traces.
                adjusted = increment - compensation
                new_total = total_charge_uas + adjusted
                if not math.isfinite(new_total):
                    raise ValueError(f"line {reader.line_num}: total charge overflows")
                compensation = (new_total - total_charge_uas) - adjusted
                total_charge_uas = new_total
            count += 1
            peak = max(peak, current)
            previous_time, previous_current = timestamp, current
    except csv.Error as exc:
        raise ValueError(f"line {reader.line_num}: invalid CSV") from exc

    if count < 2:
        raise ValueError("at least two measurements are required")
    duration = previous_time - first_time
    mean = total_charge_uas / duration
    if not math.isfinite(mean):
        raise ValueError("mean current overflows")
    return ProfileSummary(
        duration_s=duration,
        charge_uah=total_charge_uas / 3600.0,
        mean_ua=mean,
        sample_peak_ua=peak,
        samples=count,
        max_observed_gap_s=largest_gap,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="normalized time_s,current_ua file")
    parser.add_argument("--max-gap-s", type=float, required=True,
                        help="maximum permissible sample gap in seconds")
    args = parser.parse_args(argv)
    try:
        with args.csv_file.open("r", encoding="utf-8-sig", newline="") as stream:
            summary = summarize_csv(stream, args.max_gap_s)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Invalid measurement: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(summary), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
