#!/usr/bin/env python3
"""Build two temporary non-radio current measurement fixtures; no flash/export."""
import argparse
from pathlib import Path
import tempfile

from check_vendor_example import DRIVER, LINKER, SRC, LIBRARY, require_clean_inputs, run
from check_lab_example import verify_elf, RAM_START, RAM_END, STACK_BYTES
from check_ble_example import output

HERE = Path(__file__).resolve().parent
SOURCES = (SRC / 'Startup/startup_CH592.S', SRC / 'RVMSIS/core_riscv.c',
           *(DRIVER / ('CH59x_' + name + '.c') for name in
             ('sys', 'clk', 'gpio', 'pwr', 'flash')))
TARGET = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']


def inspect(elf, nm, variant):
    verify_elf(elf)
    if output([nm, '-u', elf]).strip():
        raise ValueError('Unresolved fixture references')
    symbols = {}
    for line in output([nm, '-n', elf]).splitlines():
        p = line.split()
        if len(p) == 3:
            try:
                symbols[p[2]] = int(p[0], 16)
            except ValueError:
                continue
    for name in ('main', 'GPIOA_IRQHandler', 'fmh_sleep_measure_status',
                 '_sbss', '_ebss', '_eusrstack', '_highcode_vma_start', '_highcode_vma_end'):
        if name not in symbols:
            raise ValueError('Missing fixture symbol: ' + name)
    if not RAM_START <= symbols['_sbss'] <= symbols['fmh_sleep_measure_status'] <= symbols['_ebss'] - 4 <= RAM_END - STACK_BYTES - 4:
        raise ValueError('Invalid status or stack bound')
    if symbols['_eusrstack'] != RAM_END:
        raise ValueError('Unexpected stack top')
    if not symbols['_highcode_vma_start'] <= symbols['GPIOA_IRQHandler'] < symbols['_highcode_vma_end']:
        raise ValueError('GPIO ISR must be in highcode')
    if variant and 'LowPower_Sleep' not in symbols:
        raise ValueError('Missing vendor sleep function')
    if any(n in symbols for n in ('BLE_LibInit', 'CH59x_BLEInit', 'GAPRole_BroadcasterInit')):
        raise ValueError('Radio stack unexpectedly linked')


def build(root, cc, size, nm):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    for path in SOURCES:
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    common = [*TARGET, '-std=gnu99', '-Os', '-fsigned-char', '-ffunction-sections',
              '-fdata-sections', '-fno-common', '-Werror=attributes',
              '-Werror=implicit-function-declaration', '-DDEBUG=0',
              '-I', root / DRIVER / 'inc', '-I', root / SRC / 'RVMSIS']
    with tempfile.TemporaryDirectory(prefix='fmh-sleep-measure-') as name:
        tmp = Path(name)
        objects = []
        for source in SOURCES:
            obj = tmp / (source.stem + '.o')
            run([cc, *common, '-c', root / source, '-o', obj])
            objects.append(obj)
        for variant in (0, 1):
            main = tmp / f'main{variant}.o'
            elf = tmp / f'measure{variant}.elf'
            run([cc, *common, f'-DFMH_SLEEP_MEASURE={variant}', '-c',
                 HERE / 'ch592_sleep_measure.c', '-o', main])
            unresolved = output([nm, '-u', main])
            calls_sleep = any(line.split()[-1:] == ['LowPower_Sleep']
                              for line in unresolved.splitlines())
            if calls_sleep != bool(variant):
                raise ValueError('Unexpected sleep call in application object')
            run([cc, *TARGET, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
                 '-T', root / LINKER, '-Wl,--gc-sections,--print-memory-usage',
                 main, *objects, root / LIBRARY, '-lm', '-o', elf])
            inspect(elf, nm, variant)
            print(f'PASS variant={variant}: static ELF inspection only', flush=True)
            run([size, elf])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sdk-root', type=Path, required=True)
    p.add_argument('--cc', required=True)
    p.add_argument('--size', required=True)
    p.add_argument('--nm', required=True)
    a = p.parse_args()
    build(a.sdk_root, a.cc, a.size, a.nm)
