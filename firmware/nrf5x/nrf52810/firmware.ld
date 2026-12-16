/* nRF52810: 192 kB flash, 24 kB RAM. The first 100 kB of flash are MBR and SoftDevice S112 v7.2.0. */
SEARCH_DIR(.)
GROUP(-lgcc -lc -lnosys)

MEMORY
{
  FLASH (rx) : ORIGIN = 0x19000, LENGTH = 0x30000 - 0x19000
  RAM (rwx) : ORIGIN = 0x20001400, LENGTH = 0x6000 - 0x1400
}

SECTIONS
{
  .noinit (NOLOAD) : { KEEP(*(.noinit*)) } > RAM
}
INSERT AFTER .bss;

INCLUDE "nrf_common.ld"
