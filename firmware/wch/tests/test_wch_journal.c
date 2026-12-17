/* In-memory NOR flash model; no physical flash accesses. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../wch_journal.h"

#define TOTAL_BYTES (2 * FMH_WCH_JOURNAL_BLOCK_BYTES)

static uint8_t flash[TOTAL_BYTES];
static unsigned writes, erases, fail_write, cut_bytes;
static bool fail_read, fail_erase;

static bool read_record(void *context, uint32_t offset, uint32_t *words)
{
    (void)context;
    assert(offset % FMH_WCH_JOURNAL_RECORD_BYTES == 0);
    assert(offset <= TOTAL_BYTES - FMH_WCH_JOURNAL_RECORD_BYTES);
    if (fail_read) return false;
    memcpy(words, flash + offset, FMH_WCH_JOURNAL_RECORD_BYTES);
    return true;
}

static bool program(void *context, uint32_t offset, const uint32_t *words, size_t count)
{
    (void)context;
    size_t bytes = count * sizeof(*words);
    assert((count == 4 || count == 1) && offset % 4 == 0 && offset <= TOTAL_BYTES - bytes);
    const uint8_t *input = (const uint8_t *)words;
    ++writes;
    bool interrupted = writes == fail_write;
    size_t limit = interrupted && cut_bytes < bytes ? cut_bytes : bytes;
    for (size_t i = 0; i < limit; ++i) {
        assert((flash[offset + i] & input[i]) == input[i]);
        flash[offset + i] &= input[i];
    }
    return !interrupted;
}

static bool erase(void *context, unsigned block)
{
    (void)context;
    assert(block < 2);
    ++erases;
    memset(flash + block * FMH_WCH_JOURNAL_BLOCK_BYTES, 0xFF,
           fail_erase ? cut_bytes : FMH_WCH_JOURNAL_BLOCK_BYTES);
    return !fail_erase;
}

static const fmh_wch_journal_io io = {NULL, read_record, program, erase};

static void reset(void)
{
    memset(flash, 0xFF, sizeof(flash));
    writes = erases = fail_write = cut_bytes = 0;
    fail_read = fail_erase = false;
}

static void expect(uint32_t value)
{
    uint32_t loaded = 0;
    assert(fmh_wch_journal_load(&io, &loaded) == FMH_WCH_JOURNAL_OK);
    assert(loaded == value);
}

static void test_initial_and_noop(void)
{
    reset();
    uint32_t value = 123;
    assert(fmh_wch_journal_load(&io, &value) == FMH_WCH_JOURNAL_EMPTY && value == 123);
    assert(fmh_wch_journal_save(&io, 0) == FMH_WCH_JOURNAL_OK);
    expect(0);
    assert(writes == 2 && erases == 0);
    assert(fmh_wch_journal_save(&io, 0) == FMH_WCH_JOURNAL_OK);
    assert(writes == 2 && erases == 0);
    assert(fmh_wch_journal_save(&io, UINT32_MAX) == FMH_WCH_JOURNAL_OK);
    expect(UINT32_MAX);
}

static void test_power_cut_programming(void)
{
    for (unsigned phase = 1; phase <= 2; ++phase) {
        unsigned length = phase == 1 ? 16 : 4;
        for (unsigned cut = 0; cut <= length; ++cut) {
            reset();
            assert(fmh_wch_journal_save(&io, 7) == FMH_WCH_JOURNAL_OK);
            fail_write = writes + phase;
            cut_bytes = cut;
            assert(fmh_wch_journal_save(&io, 8) == FMH_WCH_JOURNAL_IO_ERROR);
            /* A fully written commit is valid even if the vendor returned an error. */
            expect(phase == 2 && cut == length ? 8 : 7);
            fail_write = 0;
            assert(fmh_wch_journal_save(&io, 9) == FMH_WCH_JOURNAL_OK);
            expect(9);
        }
    }
}

static void test_cut_on_first_record(void)
{
    reset();
    fail_write = 1;
    cut_bytes = 5;
    assert(fmh_wch_journal_save(&io, 10) == FMH_WCH_JOURNAL_IO_ERROR);
    uint32_t value = 0;
    assert(fmh_wch_journal_load(&io, &value) == FMH_WCH_JOURNAL_EMPTY);
    fail_write = 0;
    assert(fmh_wch_journal_save(&io, 11) == FMH_WCH_JOURNAL_OK);
    expect(11);
}

static void test_rollover(void)
{
    reset();
    for (unsigned i = 1; i <= 2 * FMH_WCH_JOURNAL_SLOTS; ++i)
        assert(fmh_wch_journal_save(&io, i) == FMH_WCH_JOURNAL_OK);
    unsigned previous = 2 * FMH_WCH_JOURNAL_SLOTS;
    expect(previous);
    assert(erases == 0);
    fail_erase = true;
    cut_bytes = 731;
    assert(fmh_wch_journal_save(&io, previous + 1) == FMH_WCH_JOURNAL_IO_ERROR);
    expect(previous);
    fail_erase = false;
    assert(fmh_wch_journal_save(&io, previous + 1) == FMH_WCH_JOURNAL_OK);
    expect(previous + 1);
    assert(erases == 2);
}

static void test_corruption_and_io(void)
{
    reset();
    assert(fmh_wch_journal_save(&io, 41) == FMH_WCH_JOURNAL_OK);
    assert(fmh_wch_journal_save(&io, 42) == FMH_WCH_JOURNAL_OK);
    flash[FMH_WCH_JOURNAL_RECORD_BYTES + 8] ^= 0x01; /* simulated corruption */
    expect(41);
    unsigned old_writes = writes;
    fail_read = true;
    assert(fmh_wch_journal_save(&io, 43) == FMH_WCH_JOURNAL_IO_ERROR);
    assert(writes == old_writes && erases == 0);
    fail_read = false;
    expect(41);
}

static void test_no_valid_anchor(void)
{
    reset();
    memset(flash, 0, sizeof(flash));
    assert(fmh_wch_journal_save(&io, 1) == FMH_WCH_JOURNAL_NO_SPACE);
    assert(writes == 0 && erases == 0);
}

int main(void)
{
    test_initial_and_noop();
    test_power_cut_programming();
    test_cut_on_first_record();
    test_rollover();
    test_corruption_and_io();
    test_no_valid_anchor();
    puts("PASS: journal initial state, duplicate saves, 22 torn writes, interrupted first record, rollover/erase, CRC, IO failures and occupied blocks");
    return 0;
}
