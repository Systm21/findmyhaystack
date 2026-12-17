#include "wch_journal.h"

#define MAGIC 0x464D4831u
#define COMMIT 0x434F4D31u
#define ERASED UINT32_MAX
#define INVALID_SLOT FMH_WCH_JOURNAL_SLOTS

/* 32-byte slot: magic, sequence, value, CRC, commit marker, erased padding.
 * Payload is programmed first; the separate commit word is programmed last. */
typedef struct {
    bool valid;
    unsigned block;
    uint32_t sequence;
    uint32_t value;
    unsigned free_slot[2];
    bool all_erased[2];
} scan_result;

static uint32_t crc32_words(const uint32_t *words, unsigned count)
{
    uint32_t crc = UINT32_MAX;
    for (unsigned i = 0; i < count; ++i) {
        uint32_t word = words[i];
        for (unsigned byte = 0; byte < 4; ++byte) {
            crc ^= word & 0xFFu;
            word >>= 8;
            for (unsigned bit = 0; bit < 8; ++bit)
                crc = (crc >> 1) ^ ((crc & 1u) ? 0xEDB88320u : 0u);
        }
    }
    return ~crc;
}

static bool is_erased(const uint32_t *record)
{
    for (unsigned i = 0; i < FMH_WCH_JOURNAL_WORDS; ++i)
        if (record[i] != ERASED) return false;
    return true;
}

static bool is_valid(const uint32_t *record)
{
    return record[0] == MAGIC && record[4] == COMMIT &&
           record[3] == crc32_words(record, 3);
}

/* Serial-number arithmetic: consecutive valid records never span half of
 * the 32-bit sequence space within two bounded erase blocks. */
static bool newer(uint32_t candidate, uint32_t previous)
{
    uint32_t difference = candidate - previous;
    return difference != 0 && difference < 0x80000000u;
}

static uint32_t location(unsigned block, unsigned slot)
{
    return block * FMH_WCH_JOURNAL_BLOCK_BYTES + slot * FMH_WCH_JOURNAL_RECORD_BYTES;
}

static bool scan(const fmh_wch_journal_io *io, scan_result *result)
{
    *result = (scan_result){.free_slot = {INVALID_SLOT, INVALID_SLOT}, .all_erased = {true, true}};
    for (unsigned block = 0; block < 2; ++block) {
        for (unsigned slot = 0; slot < FMH_WCH_JOURNAL_SLOTS; ++slot) {
            uint32_t record[FMH_WCH_JOURNAL_WORDS];
            if (!io->read(io->context, location(block, slot), record)) return false;
            if (is_erased(record)) {
                if (result->free_slot[block] == INVALID_SLOT) result->free_slot[block] = slot;
                continue;
            }
            result->all_erased[block] = false;
            if (is_valid(record) && (!result->valid || newer(record[1], result->sequence))) {
                result->valid = true;
                result->block = block;
                result->sequence = record[1];
                result->value = record[2];
            }
        }
    }
    return true;
}

fmh_wch_journal_result fmh_wch_journal_load(const fmh_wch_journal_io *io, uint32_t *value)
{
    if (!io || !io->read || !value) return FMH_WCH_JOURNAL_INVALID_ARGUMENT;
    scan_result result;
    if (!scan(io, &result)) return FMH_WCH_JOURNAL_IO_ERROR;
    if (!result.valid) return FMH_WCH_JOURNAL_EMPTY;
    *value = result.value;
    return FMH_WCH_JOURNAL_OK;
}

fmh_wch_journal_result fmh_wch_journal_save(const fmh_wch_journal_io *io, uint32_t value)
{
    if (!io || !io->read || !io->program || !io->erase) return FMH_WCH_JOURNAL_INVALID_ARGUMENT;
    scan_result result;
    if (!scan(io, &result)) return FMH_WCH_JOURNAL_IO_ERROR;
    if (result.valid && result.value == value) return FMH_WCH_JOURNAL_OK;

    unsigned block = result.valid ? result.block : 0;
    unsigned slot = result.free_slot[block];
    if (slot == INVALID_SLOT) {
        block ^= 1u;
        if (result.valid) {
            /* Never erase the block containing the current committed value. */
            if (!result.all_erased[block] && !io->erase(io->context, block))
                return FMH_WCH_JOURNAL_IO_ERROR;
            slot = 0;
        } else {
            /* No committed anchor: do not erase either occupied block. */
            slot = result.free_slot[block];
            if (slot == INVALID_SLOT) return FMH_WCH_JOURNAL_NO_SPACE;
        }
    }

    uint32_t offset = location(block, slot);
    uint32_t payload[4] = {MAGIC, result.valid ? result.sequence + 1u : 0u, value, 0};
    payload[3] = crc32_words(payload, 3);
    uint32_t check[FMH_WCH_JOURNAL_WORDS];
    if (!io->read(io->context, offset, check) || !is_erased(check))
        return FMH_WCH_JOURNAL_IO_ERROR;
    if (!io->program(io->context, offset, payload, 4) || !io->read(io->context, offset, check))
        return FMH_WCH_JOURNAL_IO_ERROR;
    for (unsigned i = 0; i < 4; ++i)
        if (check[i] != payload[i]) return FMH_WCH_JOURNAL_IO_ERROR;
    if (check[4] != ERASED) return FMH_WCH_JOURNAL_IO_ERROR;
    uint32_t commit = COMMIT;
    if (!io->program(io->context, offset + 16u, &commit, 1) ||
        !io->read(io->context, offset, check) || !is_valid(check) ||
        check[1] != payload[1] || check[2] != value)
        return FMH_WCH_JOURNAL_IO_ERROR;
    return FMH_WCH_JOURNAL_OK;
}
