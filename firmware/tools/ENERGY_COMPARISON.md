# Matched-repeat measured charge comparison

Use `compare_energy_profiles.py` to compare baseline and candidate board
measurements from the same **neutral laboratory workload**. It consumes the
same normalized `time_s,current_ua` CSV format as `energy_profile.py` and
calls that tool's strict trapezoidal integrator. It does not configure any
firmware or radio, and does not predict battery life.

Prepare a JSON manifest with exactly two lists, `baseline` and `candidate`,
each with at least three independently recorded files. Every entry has
exactly `file` and `conditions`, for example:

```json
{
  "file": "baseline-1.csv",
  "conditions": {
    "board_id": "lab-board-A",
    "workload_id": "neutral-lab-sensor",
    "clock_profile": "nominal",
    "instrument_id": "meter-A",
    "instrument_config": "fixed range",
    "calibration_id": "cal-2026",
    "supply_v": 3.0,
    "temperature_c": 23.0,
    "sample_rate_hz": 1000,
    "duration_s": 60,
    "max_gap_s": 0.002
  }
}
```

The example is illustrative, not a measured trace or a recommendation
about instrument settings. Place all CSVs beneath the manifest directory,
use relative file names, and repeat the conditions exactly for every
entry in both lists. The firmware/board setting being compared belongs to
the group's baseline/candidate distinction, not to the fixed condition
fields. Capture the same physical board, workload, supply, temperature,
clock configuration, calibrated instrument and measurement settings.
Record actual instrument settings and the measurement-window definition
in the lab log. Use an adequate, empirically verified sampling bandwidth;
the declared sample rate is metadata, while observed CSV gaps are checked
by the integrator.

```sh
python3 firmware/tools/compare_energy_profiles.py measurements/manifest.json
```

The tool rejects mismatched or invalid declared conditions, missing
or malformed traces, reused files (including links), excessive sample
gaps and observed durations differing from the declared common duration
by more than 1 ppm. A zero baseline is rejected because a relative
difference cannot be calculated. A nonzero time origin is allowed. Distinct
file paths alone **cannot establish independent measurements**: record
fresh repeats, not file copies, and vary run order to limit drift.

The JSON output includes each integrated trace and the group mean charge,
sample standard deviation, observed min/max charge, candidate-minus-baseline
absolute and relative differences, and whether the observed ranges overlap.
A negative difference means less measured charge in the candidate's **same
duration/workload**. Repeat spread is descriptive, not a confidence
interval, test of statistical significance or calibrated error budget.
Nonoverlap does not certify a true improvement. Preserve raw traces,
calibration uncertainty, instrument bandwidth, measurement notes and
the broader hardware/safety qualification separately. Systematic error,
battery chemistry and circuit leakage are not modeled.
