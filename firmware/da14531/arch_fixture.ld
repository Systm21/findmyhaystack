/* SYNTHETIC LINK FIXTURE ONLY. Not a DA14531 (or any board) memory map.
 * No vector table, stack initialization, hardware reset or boot support. */
ENTRY(fmh_arch_selftest)

MEMORY
{
    FIXTURE (rx) : ORIGIN = 0x70000000, LENGTH = 64K
}

PHDRS
{
    probe PT_LOAD FLAGS(5);
}

SECTIONS
{
    .text : { *(.text .text.* .glue_7* .vfp11_veneer .v4_bx) } > FIXTURE :probe
    .rodata : { *(.rodata .rodata.*) } > FIXTURE :probe
    .ARM.extab : { *(.ARM.extab*) } > FIXTURE :probe
    .ARM.exidx : { *(.ARM.exidx*) } > FIXTURE :probe
    .data : { *(.data .data.*) } > FIXTURE :probe
    .bss (NOLOAD) : { *(.bss .bss.* COMMON) } > FIXTURE :probe
    .ARM.attributes 0 : { KEEP(*(.ARM.attributes)) } :NONE
    /DISCARD/ : { *(.note.GNU-stack .comment) }
}
ASSERT(SIZEOF(.data) == 0, "fixture must have no initialized writable state")
ASSERT(SIZEOF(.bss) == 0, "fixture must have no uninitialized writable state")
