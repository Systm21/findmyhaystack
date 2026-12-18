/*
 * Portable logic integration probe. No hardware addresses, interrupts,
 * startup, sleep instructions, radio, or board support. Host executes
 * the test; ARM build only checks architecture and linkage.
 */
#include "tick_deadline.h"
#include "power_lease.h"

#define CHECK(condition, code) do { if (!(condition)) return (code); } while (0)

/* The emitted entry is a normal C function requiring a caller and stack.
 * It is NOT a reset handler, image, or physically executable firmware. */
int fmh_arch_selftest(void)
{
    fmh_tick_deadline deadline = {0};
    fmh_power_lease lease;
    fmh_power_init(&lease, 0);

    CHECK(fmh_power_can_idle(&lease), 1);
    CHECK(fmh_power_acquire(&lease, FMH_POWER_ADC), 2);
    CHECK(!fmh_power_can_idle(&lease), 3);
    CHECK(fmh_power_acquire(&lease, FMH_POWER_BUS), 4);
    CHECK(!fmh_power_acquire(&lease, FMH_POWER_ADC), 5);

    /* Synthetic operation deadline crossing the counter rollover. */
    CHECK(fmh_tick_arm(&deadline, UINT32_MAX - 2u, 4), 6);
    CHECK(fmh_tick_poll(&deadline, 0) == FMH_TICK_WAITING, 7);
    CHECK(fmh_tick_poll(&deadline, 1) == FMH_TICK_EXPIRED, 8);
    CHECK(fmh_tick_poll(&deadline, 2) == FMH_TICK_INVALID, 9);
    CHECK(!fmh_power_release(&lease, FMH_POWER_ADC, false), 10);
    CHECK(fmh_power_release(&lease, FMH_POWER_BUS, true), 11);
    CHECK(!fmh_power_can_idle(&lease), 12);
    CHECK(!fmh_power_recover(&lease, FMH_POWER_ADC, false), 13);
    CHECK(fmh_power_recover(&lease, FMH_POWER_ADC, true), 14);
    CHECK(fmh_power_can_idle(&lease), 15);

    /* Clock ambiguity invalidates the logical deadline, not the lease. */
    CHECK(fmh_power_acquire(&lease, FMH_POWER_FLASH), 16);
    CHECK(fmh_tick_arm(&deadline, 42, 3), 17);
    CHECK(fmh_tick_poll(&deadline, 41) == FMH_TICK_INVALID, 18);
    CHECK(!fmh_power_can_idle(&lease), 19);
    CHECK(fmh_power_release(&lease, FMH_POWER_FLASH, true), 20);
    CHECK(fmh_power_can_idle(&lease), 21);
    return 0;
}

#ifdef FMH_ARCH_HOST_TEST
int main(void)
{
    return fmh_arch_selftest();
}
#endif
