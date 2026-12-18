#ifndef FMH_B85_CLOCK_RAW_H
#define FMH_B85_CLOCK_RAW_H

/* Vendor-boundary declaration deliberately avoids standard integer and bool
 * headers: the legacy B85 SDK defines its own incompatible typedefs.
 * The target adapter verifies that unsigned long is 32 bits. */
unsigned long fmh_b85_clock_now(void);

#endif
