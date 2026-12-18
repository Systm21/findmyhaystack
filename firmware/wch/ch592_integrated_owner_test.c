#include "ch592_integrated_owner.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    fmh_owner_gate gate = {0};
    for (unsigned n=0; n<50; ++n)
        assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_NO_ACTION);
    for (unsigned n=0; n<10; ++n)
        assert(fmh_owner_sample(&gate, false, false) == FMH_OWNER_NO_ACTION);
    for (unsigned n=0; n<9; ++n)
        assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_NO_ACTION);
    assert(fmh_owner_sample(&gate, false, false) == FMH_OWNER_NO_ACTION);
    for (unsigned n=0; n<9; ++n)
        assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_NO_ACTION);
    assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_START);
    for (unsigned n=0; n<50; ++n)
        assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_NO_ACTION);
    assert(fmh_owner_sample(&gate, true, true) == FMH_OWNER_CANCEL);
    assert(fmh_owner_sample(&gate, true, false) == FMH_OWNER_NO_ACTION);

    fmh_owner_gate other = {0};
    assert(fmh_owner_sample(&other, false, true) == FMH_OWNER_CANCEL);
    for (unsigned n=0; n<50; ++n)
        assert(fmh_owner_sample(&other, false, false) == FMH_OWNER_NO_ACTION);
    assert(fmh_owner_sample(&other, true, false) == FMH_OWNER_NO_ACTION);
    assert(fmh_owner_sample(NULL, false, false) == FMH_OWNER_CANCEL);
    puts("PASS physical input gate: boot hold, bounce, stop priority and one-shot");
    return 0;
}
