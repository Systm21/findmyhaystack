#ifndef FMH_WCH_JOURNAL_H
#define FMH_WCH_JOURNAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define FMH_WCH_JOURNAL_BLOCK_BYTES 4096u
#define FMH_WCH_JOURNAL_RECORD_BYTES 32u
#define FMH_WCH_JOURNAL_WORDS 8u
#define FMH_WCH_JOURNAL_SLOTS (FMH_WCH_JOURNAL_BLOCK_BYTES / FMH_WCH_JOURNAL_RECORD_BYTES)

/* Two exclusively reserved erase blocks; offsets are relative to that region.
 * Backends must not automatically erase on program, must preserve other bytes,
 * and must report completion/failure. No absolute address chosen here. */
typedef struct {
    void *context;
    bool (*read)(void *context, uint32_t offset, uint32_t words[FMH_WCH_JOURNAL_WORDS]);
    bool (*program)(void *context, uint32_t offset, const uint32_t *words, size_t count);
    bool (*erase)(void *context, unsigned block);
} fmh_wch_journal_io;

typedef enum {
    FMH_WCH_JOURNAL_OK = 0,
    FMH_WCH_JOURNAL_EMPTY,
    FMH_WCH_JOURNAL_IO_ERROR,
    FMH_WCH_JOURNAL_NO_SPACE,
    FMH_WCH_JOURNAL_INVALID_ARGUMENT
} fmh_wch_journal_result;

/* Experimental scalar storage for settings. Only task context, exclusive
 * access. The caller must handle errors; this is not wired to tracker state. */
fmh_wch_journal_result fmh_wch_journal_load(const fmh_wch_journal_io *io, uint32_t *value);
fmh_wch_journal_result fmh_wch_journal_save(const fmh_wch_journal_io *io, uint32_t value);

#endif
