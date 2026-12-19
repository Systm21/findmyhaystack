# Configuration and identity-preparation fault behavior

The shared application checks the fixed settings marker, supported flags and
reserved bytes, rejects empty/erased credentials and non-contiguous Apple
key slots, and rejects a conflicting rolling/static Google configuration.
The nRF patcher rejects incorrect credential lengths before writing bytes:
this prevents wrong-length credential writes. In addition it checks the
actual Apple write range and refuses nonblank expansion slots, requires a
complete 64-byte settings block with zero reserved bytes, and rejects
counters larger than the 32-bit field. This prevents those malformed cases
from extending the image or overwriting adjacent nonblank bytes. This is
not general binary format validation; older or nonstandard images without
zero-initialized expansion slots may be refused.

A malformed configuration initializes the existing Nordic stack only so
its idle path remains valid; there is no advertising start or timer start.
If initial rolling-identity preparation fails, no advertisement is started.
If it subsequently fails while running, the application requests stop and
latches the fault until reset; pending timer work must not start another
advertisement. The HAL now returns the SDK's stop result. The application
skips the unnecessary stop before the first start; after a start, it will
not update the controller's address or data until the SDK returns success.
Any other response (including INVALID_STATE, which SDK 11 describes as
ambiguous) latches a fault and leaves shutdown unconfirmed. Existing
timer ticks retry only stopping; no extra timer or automatic restart is
introduced. A later successful stop clears the pending stop, not the
fault. A persistent failure can mean old RF transmissions continue: SDK
status is not independent proof of RF shutdown. Physical cutoff and board
RF tests are required. No radio intervals, network formats, power settings,
or successful key-generation behavior are changed.

The host simulator covers ordinary synthetic configurations, corrupted
settings/credential slots, startup failure, runtime failure, transient and persistent stop failure. The patcher
tests cover empty, erased, short and long inputs. This is structural
validation, not authentication of the owner, cryptographic verification of
all provisioned keys, network certification, or proof of unwanted-tracking
protections. Those require separate board-level and authorized network tests.
