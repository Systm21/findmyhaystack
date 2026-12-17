#include <assert.h>
#include <stdio.h>
#include "../wch_dataflash.h"

int main(void)
{
    const uint32_t size = 0x8000u;
    const uint32_t protected_base = 0x7700u; /* deliberately unaligned test range */
    const uint32_t protected_length = 0x100u;
    assert(fmh_wch_dataflash_region_allowed(0, size, protected_base, protected_length));
    assert(fmh_wch_dataflash_region_allowed(0x5000u, size, protected_base, protected_length));
    assert(!fmh_wch_dataflash_region_allowed(0x6000u, size, protected_base, protected_length));
    assert(!fmh_wch_dataflash_region_allowed(0x7000u, size, protected_base, protected_length));
    assert(!fmh_wch_dataflash_region_allowed(0x100u, size, 0, 0));
    assert(!fmh_wch_dataflash_region_allowed(UINT32_MAX, size, 0, 0));
    assert(!fmh_wch_dataflash_region_allowed(0, 4096u, 0, 0));
    assert(!fmh_wch_dataflash_region_allowed(0, size, 0x7F00u, 0x200u));
    assert(!fmh_wch_dataflash_region_allowed(0, size, UINT32_MAX, 8u));
    assert(!fmh_wch_dataflash_region_allowed(0x7000u, size, 0, 0));
    assert(fmh_wch_dataflash_region_allowed(0x6000u, size, 0, 0));
    puts("PASS: bounds, alignment, overflow and protected erase block checks");
    return 0;
}
