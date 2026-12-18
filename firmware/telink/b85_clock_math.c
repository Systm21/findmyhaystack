#include "b85_clock.h"

bool fmh_b85_ms_to_ticks(uint32_t milliseconds, uint32_t *ticks)
{
    if (!ticks) return false;
    *ticks = 0;
    if (!milliseconds || milliseconds > UINT32_C(0x7fffffff)/16000u)
        return false;
    *ticks = milliseconds * 16000u;
    return true;
}
