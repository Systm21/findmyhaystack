#!/usr/bin/env python3
"""Build two non-radio current measurement fixtures; optional local ELF bundle."""
import argparse
import os
from pathlib import Path
import tempfile

import check_vendor_example as ch592
import ch58x_vendor_example as ch583
from check_vendor_example import run
from check_lab_example import verify_elf, RAM_START, RAM_END, STACK_BYTES
from check_ble_example import output
from measurement_bundle import sha256, validate_destination, write_bundle

HERE = Path(__file__).resolve().parent
PROFILES = {
    'ch592-reference': (ch592, 'CH592', 'CH59x', RAM_END),
    'ch583-reference': (ch583, 'CH583', 'CH58x', RAM_START + 32 * 1024),
}
TARGET = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']


def inspect(elf, nm, variant, ram_end):
    verify_elf(elf, ram_end=ram_end)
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
    if not RAM_START <= symbols['_sbss'] <= symbols['fmh_sleep_measure_status'] <= symbols['_ebss'] - 4 <= ram_end - STACK_BYTES - 4:
        raise ValueError('Invalid status or stack bound')
    if symbols['_eusrstack'] != ram_end:
        raise ValueError('Unexpected stack top')
    if not symbols['_highcode_vma_start'] <= symbols['GPIOA_IRQHandler'] < symbols['_highcode_vma_end']:
        raise ValueError('GPIO ISR must be in highcode')
    if variant and 'LowPower_Sleep' not in symbols:
        raise ValueError('Missing vendor sleep function')
    if any(n in symbols for n in ('BLE_LibInit', 'CH59x_BLEInit', 'CH58x_BLEInit', 'GAPRole_BroadcasterInit')):
        raise ValueError('Radio stack unexpectedly linked')


def build(root, cc, size, nm, profile, local_output=None):
    sdk, chip, peripheral, ram_end = PROFILES[profile]
    root = root.resolve(strict=True)
    sdk.require_clean_inputs(root)
    if local_output is not None:
        if os.environ.get('CI') or os.environ.get('GITHUB_ACTIONS'):
            raise ValueError('Local bundle creation is disabled in CI')
        local_output = validate_destination(local_output, (HERE.parents[1], root))
    sources = (sdk.SRC / f'Startup/startup_{chip}.S', sdk.SRC / 'RVMSIS/core_riscv.c',
               *(sdk.DRIVER / f'{peripheral}_{name}.c' for name in
                 ('sys', 'clk', 'gpio', 'pwr', 'flash')))
    for path in sources:
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    common = [*TARGET, '-std=gnu99', '-Os', '-fsigned-char', '-ffunction-sections',
              '-fdata-sections', '-fno-common', '-Werror=attributes',
              '-Werror=implicit-function-declaration', '-DDEBUG=0',
              '-I', root / sdk.DRIVER / 'inc', '-I', root / sdk.SRC / 'RVMSIS']
    with tempfile.TemporaryDirectory(prefix='fmh-sleep-measure-') as name:
        tmp = Path(name)
        objects = []
        for source in sources:
            obj = tmp / (source.stem + '.o')
            run([cc, *common, '-c', root / source, '-o', obj])
            objects.append(obj)
        bundle_inputs = {}
        for variant in (0, 1):
            main = tmp / f'main{variant}.o'
            elf = tmp / f'measure{variant}.elf'
            run([cc, *common, f'-DFMH_SLEEP_MEASURE={variant}',
                 f'-DFMH_SLEEP_{chip}_REFERENCE=1', '-c',
                 HERE / 'ch592_sleep_measure.c', '-o', main])
            unresolved = output([nm, '-u', main])
            calls_sleep = any(line.split()[-1:] == ['LowPower_Sleep']
                              for line in unresolved.splitlines())
            if calls_sleep != bool(variant):
                raise ValueError('Unexpected sleep call in application object')
            link_map = tmp / f'measure{variant}.map'
            run([cc, *TARGET, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
                 '-T', root / sdk.LINKER, '-Wl,--gc-sections,--print-memory-usage',
                 f'-Wl,-Map={link_map}',
                 main, *objects, root / sdk.LIBRARY, '-lm', '-o', elf])
            inspect(elf, nm, variant, ram_end)
            print(f'PASS {profile} variant={variant}: static ELF inspection only', flush=True)
            run([size, elf])
            label = 'sleep' if variant else 'active'
            bundle_inputs[f'{label}.elf'] = elf
            bundle_inputs[f'{label}.map'] = link_map
        if local_output is not None:
            metadata = {
                'profile': profile,
                'sdk_revision': output(['git', '-C', root, 'rev-parse', 'HEAD']).strip(),
                'compiler': output([cc, '--version']).splitlines()[0],
                'source_sha256': sha256(HERE / 'ch592_sleep_measure.c'),
                'linker_sha256': sha256(root / sdk.LINKER),
                'nominal_ram_end': hex(ram_end),
            }
            result = write_bundle(local_output, (HERE.parents[1], root), bundle_inputs, metadata)
            print(f'Local inspected non-radio ELF bundle: {result}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sdk-root', type=Path, required=True)
    p.add_argument('--cc', required=True)
    p.add_argument('--size', required=True)
    p.add_argument('--nm', required=True)
    p.add_argument('--profile', choices=PROFILES, required=True)
    p.add_argument('--local-output-dir', type=Path,
                   help='New directory outside the source and SDK checkouts')
    p.add_argument('--local-bench-reviewed', action='store_true',
                   help='Confirm vendor SDK use rights and exact reference board review')
    a = p.parse_args()
    if bool(a.local_output_dir) != a.local_bench_reviewed:
        p.error('Local output requires both --local-output-dir and --local-bench-reviewed')
    build(a.sdk_root, a.cc, a.size, a.nm, a.profile, a.local_output_dir)
