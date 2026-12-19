# Configuration and identity-preparation fault behavior

The shared application checks the fixed settings marker, supported flags and
reserved bytes, rejects empty/erased credentials and non-contiguous Apple
key slots, and rejects a conflicting rolling/static Google configuration.
The nRF patcher rejects incorrect credential lengths before writing bytes:
this prevents Python slice assignment from resizing the image.

A malformed configuration initializes the existing Nordic stack only so
its idle path remains valid; there is no advertising start or timer start.
If initial rolling-identity preparation fails, no advertisement is started.
If it subsequently fails while running, the application requests stop and
latches the fault until reset; pending timer work must not start another
advertisement. This is a software fail-closed request, **not** independent
evidence of physical RF shutdown: the existing void HAL cannot report
completion. The fixed timer may continue firing after a runtime fault; the
main loop does not process those ticks. No radio intervals, network formats,
power settings, or successful key-generation behavior are changed.

The host simulator covers ordinary synthetic configurations, corrupted
settings/credential slots, startup failure and runtime failure. The patcher
tests cover empty, erased, short and long inputs. This is structural
validation, not authentication of the owner, cryptographic verification of
all provisioned keys, network certification, or proof of unwanted-tracking
protections. Those require separate board-level and authorized network tests.
