#include "../tick_deadline.h"
#include <assert.h>
#include <stdio.h>
#include <stddef.h>

int main(void)
{
    fmh_tick_deadline t = {0};
    assert(fmh_tick_poll(&t, 0) == FMH_TICK_INVALID);
    assert(!fmh_tick_arm(NULL, 0, 1));
    assert(!fmh_tick_arm(&t, 0, 0));
    assert(!fmh_tick_arm(&t, 0, 0x80000000u));
    assert(fmh_tick_arm(&t, 123, 10));
    assert(fmh_tick_poll(&t, 123) == FMH_TICK_WAITING);
    assert(fmh_tick_poll(&t, 132) == FMH_TICK_WAITING);
    assert(fmh_tick_poll(&t, 133) == FMH_TICK_EXPIRED);
    assert(fmh_tick_poll(&t, 134) == FMH_TICK_INVALID);
    for (uint32_t interval = 1; interval <= 128; ++interval)
        for (uint32_t offset = 0; offset <= 128; ++offset) {
            uint32_t start = UINT32_MAX-64;
            assert(fmh_tick_arm(&t, start, interval));
            assert(fmh_tick_poll(&t, start+offset) ==
                   (offset < interval ? FMH_TICK_WAITING : FMH_TICK_EXPIRED));
        }
    assert(fmh_tick_arm(&t, 99, 10));
    assert(fmh_tick_poll(&t, 98) == FMH_TICK_INVALID);
    assert(fmh_tick_arm(&t, 0, 0x7fffffffu));
    assert(fmh_tick_poll(&t, 0x7fffffffu) == FMH_TICK_EXPIRED);
    assert(fmh_tick_arm(&t, 0, 1));
    assert(fmh_tick_poll(&t, 0x80000000u) == FMH_TICK_INVALID);
    assert(fmh_tick_arm(&t, 0, 10));
    fmh_tick_invalidate(&t);
    assert(fmh_tick_poll(&t, 1) == FMH_TICK_INVALID);
    puts("PASS portable tick deadline rollover, expiry and ambiguity tests");
}
