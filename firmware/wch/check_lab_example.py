#!/usr/bin/env python3
"""Link a synthetic non-radio CH592 lab program using pinned vendor startup.

Only ephemeral ELF, map and object files in a temporary directory. Never
runs target code, writes flash, creates an image, or exports artifacts.
No BLE/HAL or peripheral driver module is linked.
"""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from check_vendor_example import (
    DRIVER, LINKER, SRC, require_clean_inputs, run,
)

# Exact fixed regions selected by the pinned vendor Link.ld, not measured
# board memory. The linker reserves a 512-byte nominal user stack.
FLASH_END = 448 * 1024
RAM_START = 0x20000000
RAM_END = RAM_START + 26 * 1024
STACK_BYTES = 512

HERE = Path(__file__).resolve().parent
LAB_SOURCES = tuple(HERE / n for n in ('ch592_lab_main.c',
                                      'wch_battery.c', 'wch_sleep_plan.c')) + (HERE.parent / 'platform/power_lease.c',)


def within_region(start, length, *, ram_end=RAM_END):
    end = start + length
    return ((0 <= start <= end <= FLASH_END) or
            (RAM_START <= start <= end <= ram_end))


def verify_elf(path, *, ram_end=RAM_END):
    data = path.read_bytes()
    if (len(data) < 52 or data[:6] != b'\x7fELF\x01\x01' or
            struct.unpack_from('<HHI', data, 16) != (2, 243, 1)):
        raise ValueError('Expected little-endian executable RV32 ELF')
    entry, phoff = struct.unpack_from('<II', data, 24)
    phentsize, phnum = struct.unpack_from('<HH', data, 42)
    if entry != 0 or phentsize != 32 or not phnum or phoff < 52 or phoff + phentsize * phnum > len(data):
        raise ValueError('Unexpected entry point or program header table')
    segments = []
    for pos in range(phoff, phoff + phentsize * phnum, phentsize):
        typ, offset, vaddr, paddr, filesz, memsz, flags, _ = struct.unpack_from('<8I', data, pos)
        if typ != 1:  # PT_LOAD
            continue
        if (filesz > memsz or (filesz and offset + filesz > len(data))
                or not within_region(vaddr, memsz, ram_end=ram_end)):
            raise ValueError('LOAD segment exceeds pinned SDK address ranges')
        if filesz and not 0 <= paddr < paddr + filesz <= FLASH_END:
            raise ValueError('LOAD segment initializer exceeds pinned FLASH range')
        segments.append((vaddr, memsz, flags))
    if not segments or not any(addr == entry and size > 0 and flags & 1
                               for addr, size, flags in segments):
        raise ValueError('No executable LOAD segment containing entry')


def verify_symbols(elf, nm):
    # A target main has no unresolved SDK calls; matching WCH binutils only.
    if subprocess.check_output([nm, '-u', str(elf)], text=True).strip():
        raise ValueError('Unresolved symbol in laboratory ELF')
    symbols = {}
    for line in subprocess.check_output([nm, '-n', str(elf)], text=True).splitlines():
        p = line.split()
        if len(p) == 3:
            try:
                symbols[p[2]] = int(p[0], 16)
            except ValueError:
                continue
    for name in ('_start', 'main', '_highcode_vma_start', '_highcode_vma_end',
                 '_highcode_lma', '_data_vma', '_edata', '_data_lma',
                 '_sbss', '_ebss', '_eusrstack', 'fmh_ch592_lab_status',
                 'fmh_wch_battery_convert', 'fmh_wch_plan_sleep'):
        if name not in symbols:
            raise ValueError(f'Missing expected linked symbol {name}')
    s = symbols
    if s['_start'] != 0 or s['_eusrstack'] != RAM_END:
        raise ValueError('Unexpected vendor entry/stack address')
    if not (RAM_START == s['_highcode_vma_start'] <= s['_highcode_vma_end']
            <= s['_data_vma'] <= s['_edata'] <= s['_sbss'] <= s['_ebss']
            <= RAM_END - STACK_BYTES):
        raise ValueError('Static SRAM layout exceeds selected stack boundary')
    for start, end, lma in (('_highcode_vma_start', '_highcode_vma_end', '_highcode_lma'),
                            ('_data_vma', '_edata', '_data_lma')):
        if not 0 <= s[lma] <= s[lma] + (s[end] - s[start]) <= FLASH_END:
            raise ValueError('RAM initializer exceeds configured FLASH region')
    status = s['fmh_ch592_lab_status']
    if not (s['_sbss'] <= status and status + 4 <= s['_ebss'] and status % 4 == 0):
        raise ValueError('Diagnostic word is not aligned in initialized BSS')
    for fn in ('main', 'fmh_wch_battery_convert', 'fmh_wch_plan_sleep'):
        if not 0 <= s[fn] < FLASH_END:
            raise ValueError(f'Expected application flash symbol: {fn}')
    print(f'Static SRAM span through BSS: {s["_ebss"] - RAM_START} bytes')
    print(f'Nominal pinned linker stack reserve: {STACK_BYTES} bytes')
    print('These are linker observations only, not hardware/runtime stack measurements.')


def build(root, cc, size, nm):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    run([cc, '--version'])
    # Exact same architecture, compiler/ABI settings and pinned linker as the
    # successful vendor-PWM gate. No peripheral driver objects or ISP archive
    # are necessary in this pure arithmetic self-test, and none are linked.
    target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
    flags = [*target, '-std=gnu99', '-Os', '-fsigned-char', '-ffunction-sections',
             '-fdata-sections', '-fno-common', '-Werror=attributes', '-DDEBUG=0',
             '-I', root / DRIVER / 'inc', '-I', root / SRC / 'RVMSIS']
    with tempfile.TemporaryDirectory(prefix='fmh-ch592-lab-') as name:
        tmp = Path(name)
        abi = tmp / 'fast_interrupt.c'
        abi.write_text('__attribute__((interrupt("WCH-Interrupt-fast"))) '
                       'void probe_handler(void) {}\n')
        run([cc, *target, '-Werror=attributes', '-c', abi, '-o', tmp / 'abi.o'])
        objects = []
        for source in (root / SRC / 'Startup/startup_CH592.S', *LAB_SOURCES):
            obj = tmp / (source.stem + '.o')
            run([cc, *flags, '-c', source, '-o', obj])
            objects.append(obj)
        elf = tmp / 'ch592_lab.elf'
        run([cc, *target, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
             '-T', root / LINKER, '-Wl,--gc-sections,--print-memory-usage',
             f'-Wl,-Map={tmp / "ch592_lab.map"}', *objects, '-o', elf])
        verify_elf(elf)
        verify_symbols(elf, nm)
        run([size, elf])
    print('PASS: synthetic CH592 diagnostic linked and inspected. No target execution, image or artifact.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-root', type=Path, required=True)
    parser.add_argument('--cc', required=True, help='WCH-capable GCC executable')
    parser.add_argument('--size', required=True, help='Matching binutils size executable')
    parser.add_argument('--nm', required=True, help='Matching binutils nm executable')
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.size, args.nm)


if __name__ == '__main__':
    main()
