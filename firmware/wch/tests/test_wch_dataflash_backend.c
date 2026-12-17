#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "CONFIG.h"
#include "../wch_dataflash.h"

static uint8_t memory[EEPROM_MAX_SIZE];
static unsigned calls;
#define TEST_BASE 0x2000u /* fake address, not a physical allocation */

static void check_range(uint32_t address, uint32_t length, const void *buffer)
{
    ++calls;
    assert(address >= TEST_BASE && address <= TEST_BASE + FMH_WCH_DATAFLASH_REGION_BYTES);
    assert(length <= TEST_BASE + FMH_WCH_DATAFLASH_REGION_BYTES - address);
    if (buffer) assert((uintptr_t)buffer % 4u == 0);
}
uint32_t EEPROM_READ(uint32_t address, void *buffer, uint32_t length)
{
    check_range(address, length, buffer);
    memcpy(buffer, memory + address, length);
    return 0;
}
uint32_t EEPROM_WRITE(uint32_t address, void *buffer, uint32_t length)
{
    check_range(address, length, buffer);
    assert(length == 4 || length == 16);
    uint8_t *bytes = buffer;
    for (unsigned i = 0; i < length; ++i) {
        assert((memory[address + i] & bytes[i]) == bytes[i]);
        memory[address + i] &= bytes[i];
    }
    return 0;
}
uint32_t EEPROM_ERASE(uint32_t address, uint32_t length)
{
    check_range(address, length, NULL);
    assert(address % EEPROM_BLOCK_SIZE == 0 && length == EEPROM_BLOCK_SIZE);
    memset(memory + address, 0xFF, length);
    return 0;
}

int main(void)
{
    memset(memory, 0xFF, sizeof(memory));
    fmh_wch_dataflash context;
    fmh_wch_journal_io io;
    assert(!fmh_wch_dataflash_open(&context, 0x6000u, &io));
    assert(!context.ready && !io.read && calls == 0);
    assert(fmh_wch_dataflash_open(&context, TEST_BASE, &io));
    assert(context.ready && calls == 0);
    uint32_t words[8] = {0};
    assert(!io.read(io.context, 4, words));
    assert(!io.read(io.context, UINT32_MAX, words));
    assert(!io.program(io.context, 4, words, 4));
    assert(!io.program(io.context, 0, words, 1));
    assert(!io.program(io.context, UINT32_MAX - 15u, words, 1));
    assert(!io.erase(io.context, 2));
    assert(calls == 0);
    assert(fmh_wch_journal_save(&io, 123) == FMH_WCH_JOURNAL_OK);
    uint32_t value = 0;
    assert(fmh_wch_journal_load(&io, &value) == FMH_WCH_JOURNAL_OK && value == 123);
    assert(io.erase(io.context, 1)); /* test only; mock has no hardware */
    assert(calls > 0);
    puts("PASS: simulated SDK backend, address bounds, alignment, journal round trip");
    return 0;
}
