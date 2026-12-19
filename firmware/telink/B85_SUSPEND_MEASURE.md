# B85 reference one-shot suspend measurement

Two non-radio reference builds use the pinned TC32 compiler, startup, driver
archive and unchanged PM_Demo main. Only its application translation unit is
replaced by the explicit bench fixture. It does not initialize a BLE
application or send location advertisements, and it configures no LED,
UART, other GPIO, or flash writes. The vendor initialization is unchanged.

Verify the reference board schematic, part, PD0 pad and active-high input
before using it. Do not assume the TB-04 or any other module exposes that
pin, or that its circuit is safe to use as an input. An independent supply
cutoff and a regulated, current-limited test supply are required. No image
is exported or flashed by CI.

A new press/release arms the one-shot test; the next press supplies the wake
event. Both variants use the same local gate and vendor 24 MHz RC calibration
before observation. The active baseline waits awake; the candidate uses
vendor suspend (not deep sleep, not reset-on-wake). Status 1 means waiting,
2 means armed, 3 means the high input and the RAM probe were observed after
the observation, 4 means those observations failed. The raw SDK return and
wake-source words are separately retained for inspection; -1 means unset.
Neither the status nor the flags prove physical suspend or wake. There can
be early input, timing races, other wake causes or a dropped pulse. Reject
ambiguous traces, and reset manually between repeats. No automatic reentry.

After board review, acquire equal-duration, independent measurements with
the same physical board, meter, input circuit, voltage and temperature.
Exclude boot, local input transitions, calibration and post-wake polling
from the steady-state windows; record their charge separately. Use the
existing matched-repeat profiler and verify an actual low-current plateau,
the wake event and the observed return. These are isolated non-radio
measurements, not a tracking workload or battery-lifetime prediction.
