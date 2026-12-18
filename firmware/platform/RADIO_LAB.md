# Local one-shot radio lifecycle qualification

`radio_lab.c` is a vendor-independent state machine, not a radio driver. It emits only a neutral diagnostic-start intent, a stop-and-fence intent, or a request for independent physical shutdown. It emits no packet, address, key, location, network or protocol data, and has no access to the location application. It must not be linked to tracker firmware or used as evidence of network support.

## Adapter contract

- Zero-initialize the object and call `fmh_radio_lab_init` only once per independently secured session. All later events run in one serialized task context. Queue SDK callbacks and physical owner events into that context; do not call the state machine from interrupts. The returned action must be consumed immediately and exactly once; if the driver rejects a submission, report `SDK_FAILURE`.
- Before allowing any neutral activity, the adapter must verify the radio is inactive and outstanding start work cannot take effect, then acknowledge the initial stop token. A fresh physical owner start is required for the single diagnostic session. Shutdown is latched for the rest of the session.
- A start confirmation means verified activity, not the SDK accepted the command. A stop barrier is stronger than an observed idle state: no earlier queued start may subsequently become active. If an SDK cannot meet that contract, acknowledge neither success nor physical isolation. Use independent physical shutdown instead. Tokens are local to a secured session; stale callbacks must be drained before a new session.
- Poll with a separately supervised monotonic 64-bit millisecond time source. SDK transition acknowledgements have a 1 s illustrative lab deadline, and the neutral diagnostic stage has a 5 s illustrative upper scheduling bound measured from the start request. These are not advertising intervals, network settings or actual guaranteed RF bounds. A blocked scheduler cannot execute a returned shutdown action. A physical owner cutoff and independent hardware watchdog/cutoff must enforce cessation even if firmware or SDK is stuck, with allowance for stop latency.
- SDK failure, inconsistent callback ordering, invalid state/time, and timeout do not prove inactivity. On `REQUEST_PHYSICAL_SHUTDOWN`, engage an independent physical cutoff and give locally visible fault feedback; do not present “off” until external verification proves isolation and no pending work can resume. `PHYSICAL_OFF_CONFIRMED` represents only that independent evidence. SDK stop confirmations after a stop timeout do not clear uncertainty.
- Tests use model events only. SDK event mapping, target memory layout, watchdog, external shutdown, latency and external RF observations remain hardware-validation gates. No target is enabled or integrated by this module.

## Host verification

From the repository root:

```sh
cc -std=c99 -Wall -Wextra -Werror -pedantic \
   -I firmware/platform firmware/platform/radio_lab.c \
   firmware/platform/tests/test_radio_lab.c -o /tmp/fmh_radio_lab_test
/tmp/fmh_radio_lab_test
```

The six test groups exercise the one-shot lifecycle, owner shutdown before/during/after activation, stop/start race ordering and fencing, exact-deadline behavior, SDK rejections, invalid events, stale tokens, backwards time and near-maximum timestamps. These are pure host tests and do not establish radio safety or device support.
