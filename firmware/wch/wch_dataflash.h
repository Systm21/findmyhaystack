#ifndef FMH_WCH_DATAFLASH_H
#define FMH_WCH_DATAFLASH_H

#include "wch_journal.h"

#define FMH_WCH_DATAFLASH_REGION_BYTES (2u * FMH_WCH_JOURNAL_BLOCK_BYTES)

/* A pure range check, including complete erase blocks of a protected region.
 * A zero protected length means no protected region. All offsets are relative
 * to DataFlash, never CodeFlash. */
static inline bool fmh_wch_dataflash_region_allowed(uint32_t base, uint32_t capacity,
                                                     uint32_t protected_base, uint32_t protected_length)
{
    const uint32_t block = FMH_WCH_JOURNAL_BLOCK_BYTES;
    if (capacity % block || base % block || capacity < FMH_WCH_DATAFLASH_REGION_BYTES ||
            base > capacity - FMH_WCH_DATAFLASH_REGION_BYTES)
        return false;
    if (protected_length == 0) return true;
    if (protected_base >= capacity || protected_length > capacity - protected_base) return false;
    uint32_t protected_first = protected_base / block;
    uint32_t protected_last = (protected_base + protected_length - 1u) / block;
    uint32_t first = base / block;
    uint32_t last = first + 1u;
    return last < protected_first || first > protected_last;
}

typedef struct {
    uint32_t base;
    bool ready;
} fmh_wch_dataflash;

/* No default address: caller must explicitly own/reserve both blocks and
 * verify all other users of DataFlash. Checks SDK-configured BLE SNV range.
 * No reads/writes on open. Keep context alive and unmodified while in use.
 * Task context and exclusive access only; never from an interrupt. */
bool fmh_wch_dataflash_open(fmh_wch_dataflash *context, uint32_t base, fmh_wch_journal_io *io);

#endif
