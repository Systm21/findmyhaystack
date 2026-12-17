/* Experimental CH592 DataFlash backend, not connected to the application. */
#include "CONFIG.h"
#include "wch_dataflash.h"

_Static_assert(EEPROM_BLOCK_SIZE == FMH_WCH_JOURNAL_BLOCK_BYTES, "WCH erase block mismatch");
_Static_assert(EEPROM_MAX_SIZE == 0x8000, "Unexpected DataFlash capacity");
_Static_assert(EEPROM_PAGE_SIZE % FMH_WCH_JOURNAL_RECORD_BYTES == 0, "Record crosses program page");

static bool read_record(void *opaque, uint32_t offset, uint32_t *words)
{
    fmh_wch_dataflash *context = opaque;
    if (!context || !context->ready || !words || offset % FMH_WCH_JOURNAL_RECORD_BYTES ||
            offset > FMH_WCH_DATAFLASH_REGION_BYTES - FMH_WCH_JOURNAL_RECORD_BYTES)
        return false;
    uint32_t aligned[FMH_WCH_JOURNAL_WORDS];
    if (EEPROM_READ(context->base + offset, aligned, sizeof(aligned)) != 0) return false;
    for (unsigned i = 0; i < FMH_WCH_JOURNAL_WORDS; ++i) words[i] = aligned[i];
    return true;
}

static bool program_record(void *opaque, uint32_t offset, const uint32_t *words, size_t count)
{
    fmh_wch_dataflash *context = opaque;
    if (!context || !context->ready || !words) return false;
    /* Only the two journal program operations are exposed. Both fit in a
     * single 256-byte DataFlash page and use aligned, RAM-resident buffers. */
    if (!((count == 4 && offset % FMH_WCH_JOURNAL_RECORD_BYTES == 0) ||
          (count == 1 && offset % FMH_WCH_JOURNAL_RECORD_BYTES == 16u))) return false;
    if (offset > FMH_WCH_DATAFLASH_REGION_BYTES - count * sizeof(uint32_t)) return false;
    uint32_t aligned[4];
    for (size_t i = 0; i < count; ++i) aligned[i] = words[i];
    return EEPROM_WRITE(context->base + offset, aligned, count * sizeof(uint32_t)) == 0;
}

static bool erase_block(void *opaque, unsigned block)
{
    fmh_wch_dataflash *context = opaque;
    if (!context || !context->ready || block >= 2) return false;
    /* CH592A needs full 4 KiB aligned erase blocks. Never erase smaller pages. */
    return EEPROM_ERASE(context->base + block * EEPROM_BLOCK_SIZE, EEPROM_BLOCK_SIZE) == 0;
}

bool fmh_wch_dataflash_open(fmh_wch_dataflash *context, uint32_t base, fmh_wch_journal_io *io)
{
    if (!context || !io) return false;
    *context = (fmh_wch_dataflash){0};
    *io = (fmh_wch_journal_io){0};
    uint32_t protected_base = 0, protected_length = 0;
#if defined(BLE_SNV) && BLE_SNV == TRUE
    _Static_assert((uint64_t)BLE_SNV_BLOCK * (uint64_t)BLE_SNV_NUM <= EEPROM_MAX_SIZE,
                   "Invalid BLE SNV configuration");
    protected_base = BLE_SNV_ADDR;
    protected_length = BLE_SNV_BLOCK * BLE_SNV_NUM;
    if (!protected_length) return false;
#endif
    if (!fmh_wch_dataflash_region_allowed(base, EEPROM_MAX_SIZE, protected_base, protected_length)) return false;
    context->base = base;
    context->ready = true;
    *io = (fmh_wch_journal_io){context, read_record, program_record, erase_block};
    return true;
}
