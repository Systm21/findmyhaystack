#include "b85_clock.h"
#include "timer.h"

/* C99-compatible compile guards for the vendor TC32 GCC. */
typedef char b85_timer_rate_must_match[
    CLOCK_16M_SYS_TIMER_CLK_1MS == 16000 ? 1 : -1];
typedef char b85_timer_word_must_match[sizeof(unsigned long) == 4 ? 1 : -1];

uint32_t fmh_b85_clock_now(void)
{
    return (uint32_t)clock_time();
}

