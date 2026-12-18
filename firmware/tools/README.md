# Generic hardware current profiling

Use the same calibrated profiler, wiring, supply, board, temperature, clock
configuration and functional workload to compare firmware builds. Retain the
original capture and note measurement range, bandwidth, sampling rate,
instrument overloads, and any dropped samples. Remove debug instrumentation
from power measurements if it changes current or timing. Validate functionality
and owner/safety behavior separately; lower current alone is not a pass.

Export or normalize the current trace to UTF-8 CSV with exactly these units
and columns:

```csv
time_s,current_ua
0.0,12.0
0.1,14.0
0.2,12.0
```

These three values are synthetic, not actual device measurements.

```sh
python3 firmware/tools/energy_profile.py measurement.csv --max-gap-s 0.101
```

Choose the gap limit from the actual capture configuration, including known
timestamp precision; do not make it arbitrarily large to accept missing data.
The tool rejects invalid, nonfinite, unordered, duplicate or negative
measurements, missing/extra fields, large gaps and overflow. It reports sample
count, duration, observed maximum gap, trapezoid-integrated charge in µAh,
time-weighted average current in µA and maximum sampled current in µA. The
sample maximum is not the true electrical peak; insufficient instrument
bandwidth or sample frequency may hide transient current. Smaller gaps are
not proof that no samples were lost. Numerical interpolation estimates
charge only within the recorded time span, not before or after it.

Each report describes one trace. Compare multiple representative captures
under unchanged conditions. The tool does not guess usable battery capacity,
cell self-discharge, regulator losses or lifetime. No measured power claim
is made by the project until actual captures and functional verification
are available.
