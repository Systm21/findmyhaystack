# Portable platform qualification components

These are independently testable components for hardware bring-up, not a
new supported tracker or a release image. The Nordic application is still
the reference for existing behavior.

## Power resource guard

`power_lease` models exclusive ADC, flash and bus operations. Acquire a
resource in serialized task context **before** touching hardware; hold it
until the driver has confirmed completion and physical deinitialization.
On failure, release with false, which latches a fault rather than allowing
a sleeping CPU to hide a still-active peripheral. Recover only after the
driver has independently reset/recovered the resource and confirmed it
is off. After reset, pass unknown initial resources to initialization;
use zero only if startup has established that all resources are idle.

The idle predicate is necessary but not sufficient for a sleep entry.
The platform's SDK scheduler, interrupts, BLE controller, clocks, wake
sources and hardware errata still dictate when and how sleep is allowed.
No callbacks are invoked and no hardware commands are issued by this
module. In particular it must not be used in an ISR without a separate
synchronization contract.

The host test exercises concurrent independent acquisitions, duplicate
acquisitions, invalid masks, cleanup failure and explicit recovery.
CH592 builds the same source into the non-radio synthetic lab ELF; TC32
and Cortex-M0+ builds compile the same C99 source as a separate object.
This does not show measured current reduction or correctness on silicon.

## Measurement acceptance

Before reporting a reduction, use a calibrated current capture on the
same board and supply across reference and candidate runs with equivalent
functionality, including owner controls and applicable unwanted-tracker
protections. Record firmware commits, board/chip revision, supply voltage,
temperature, debug state, measurement instrument, range, sample rate and
test mode. Collect repeated idle and active traces and use
`firmware/tools/energy_profile.py` to integrate measured charge. No
battery-lifetime claim follows from a host test or compiler result.

## Local radio lab lifecycle

`radio_lab` models a single local owner-initiated test session with
asynchronous start and stop completion, monotonic deadlines, cancellation
and a stop fence against older start commands. A fault that prevents
confirmation requires independently verified physical isolation. This
module does not send anything, schedule advertisements or implement any
network-specific behavior. It is not connected to the tracker application
or to the CH592-specific diagnostic.

## Nonblocking ADC transaction

`adc_session` combines the generic timer and resource lease to permit
event-driven neutral ADC diagnostics without blocking while a conversion is
pending. The hardware adapter supplies prompt start/poll/stop callbacks and
owns hardware selection, calibration and reference settling. The state
machine keeps a result private until the driver has confirmed conversion
and peripheral shutdown; start rejection, conversion error, clock anomaly,
timeout and manual cancellation all enter cleanup. A cleanup failure
latches the ADC fault and prevents a new session even with a different
guard until explicit recovery on the original guard. A caller must actually
reset the hardware and verify release before supplying that confirmation.

The host tests use synthetic samples and clock wraparound. This module is
not wired into existing tracker firmware and no physical current reduction
is established. A backend must be separately qualified on its exact silicon.
