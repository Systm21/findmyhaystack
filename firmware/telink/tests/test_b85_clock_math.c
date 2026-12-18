#include "../b85_clock.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
int main(void)
{
    uint32_t v = 123;
    assert(!fmh_b85_ms_to_ticks(0, &v) && v == 0);
    assert(!fmh_b85_ms_to_ticks(1, NULL));
    assert(fmh_b85_ms_to_ticks(1, &v) && v == 16000);
    assert(fmh_b85_ms_to_ticks(1000, &v) && v == 16000000);
    assert(fmh_b85_ms_to_ticks(134217, &v) && v == 2147472000u);
    assert(!fmh_b85_ms_to_ticks(134218, &v) && v == 0);
    assert(!fmh_b85_ms_to_ticks(UINT32_MAX, &v) && v == 0);
    puts("PASS B85 system timer tick conversion bounds");
}
