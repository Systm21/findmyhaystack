#include "../power_lease.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>

int main(void)
{
    fmh_power_lease g;
    uint32_t r[] = {FMH_POWER_ADC, FMH_POWER_FLASH, FMH_POWER_BUS};
    unsigned i, j;
    fmh_power_init(NULL, 0);
    assert(!fmh_power_can_idle(NULL));
    assert(!fmh_power_acquire(NULL, FMH_POWER_ADC));
    assert(!fmh_power_release(NULL, FMH_POWER_ADC, true));
    assert(!fmh_power_recover(NULL, FMH_POWER_ADC, true));

    for (i = 0; i < 3; ++i) {
        fmh_power_init(&g, r[i]);
        assert(!fmh_power_can_idle(&g));
        assert(!fmh_power_acquire(&g, r[i]));
        assert(!fmh_power_recover(&g, r[i], false));
        assert(fmh_power_recover(&g, r[i], true));
        assert(fmh_power_can_idle(&g));
        for (j = 0; j < 3; ++j) {
            fmh_power_init(&g, 0);
            assert(fmh_power_acquire(&g, r[i]));
            assert(!fmh_power_acquire(&g, r[i]));
            assert(!fmh_power_can_idle(&g));
            if (r[i] != r[j]) {
                assert(fmh_power_acquire(&g, r[j]));
                assert(fmh_power_release(&g, r[j], true));
                assert(!fmh_power_can_idle(&g));
            }
            assert(!fmh_power_release(&g, r[i], false));
            assert(!fmh_power_can_idle(&g));
            assert(!fmh_power_acquire(&g, r[i]));
            assert(!fmh_power_release(&g, r[i], true));
            assert(!fmh_power_recover(&g, r[i], false));
            assert(fmh_power_recover(&g, r[i], true));
            assert(fmh_power_can_idle(&g));
        }
    }
    fmh_power_init(&g, UINT32_MAX);
    assert(g.faulted == FMH_POWER_ALL);
    assert(!fmh_power_can_idle(&g));
    for (i = 0; i < 3; ++i) assert(fmh_power_recover(&g, r[i], true));
    assert(fmh_power_can_idle(&g));
    assert(!fmh_power_acquire(&g, 0));
    assert(!fmh_power_acquire(&g, FMH_POWER_ALL));
    assert(!fmh_power_acquire(&g, UINT32_C(8)));
    assert(fmh_power_can_idle(&g));
    puts("PASS independent hardware idle guard and fault recovery");
    return 0;
}
