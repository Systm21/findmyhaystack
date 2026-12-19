#!/usr/bin/env python3
"""Link an isolated CH592 non-radio ADC bench with the pinned SDK."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_vendor_example import DRIVER, LINKER, SRC, LIBRARY, require_clean_inputs, run
from check_ble_example import output, verify_object
from check_lab_example import verify_elf, RAM_START, RAM_END, STACK_BYTES

HERE = Path(__file__).resolve().parent
APP = tuple(HERE / n for n in ('ch592_adc_bench_main.c', 'ch592_adc_diagnostic.c',
                              'wch_battery_lab.c', 'wch_battery.c', 'ch592_integrated_owner.c'))
VENDOR = (SRC / 'Startup/startup_CH592.S', SRC / 'RVMSIS/core_riscv.c',
          *(DRIVER / f'CH59x_{n}.c' for n in ('adc', 'sys', 'clk', 'gpio', 'pwr', 'flash')))


def inspect(elf, nm):
    verify_elf(elf)
    if output([nm, '-u', elf]).strip():
        raise ValueError('Unresolved ADC bench symbols')
    addresses, sizes = {}, {}
    for line in output([nm, '-n', '-S', elf]).splitlines():
        fields = line.split()
        if len(fields) not in (3, 4):
            continue
        try:
            addresses[fields[-1]] = int(fields[0], 16)
            if len(fields) == 4:
                sizes[fields[-1]] = int(fields[1], 16)
        except ValueError:
            continue
    required = {'main', 'fmh_adc_bench_status', 'fmh_adc_bench_raw',
                'fmh_ch592_adc_diag_run', 'fmh_wch_battery_lab_read',
                'ADC_InterBATSampInit', 'fmh_owner_sample', '_sbss', '_ebss', '_eusrstack'}
    if required - addresses.keys():
        raise ValueError(f'Missing expected ADC bench symbols: {required - addresses.keys()}')
    if not (RAM_START <= addresses['_sbss'] <= addresses['_ebss'] <= RAM_END - STACK_BYTES
            and addresses['_eusrstack'] == RAM_END):
        raise ValueError('Unexpected BSS or stack boundary')
    for name, length in (('fmh_adc_bench_status', 4), ('fmh_adc_bench_raw', 10)):
        if sizes.get(name) != length or not (addresses['_sbss'] <= addresses[name]
                                            <= addresses['_ebss'] - length):
            raise ValueError(f'Unexpected debug field: {name}')
    forbidden = {'BLE_LibInit', 'CH59x_BLEInit', 'GAPRole_BroadcasterInit',
                 'LowPower_Sleep', 'fmh_app_init', 'fmh_app_step'}
    if forbidden & addresses.keys():
        raise ValueError(f'Unexpected application, radio or sleep symbols: {forbidden & addresses.keys()}')
    print('ADC bench linked; debug fields checked. No target execution.')


def build(root, cc, size, nm):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    for path in (*VENDOR, LINKER, LIBRARY):
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
    flags = [*target, '-std=gnu11', '-Os', '-fsigned-char', '-ffunction-sections',
             '-fdata-sections', '-fno-common', '-Werror=attributes',
             '-Werror=implicit-function-declaration', '-DDEBUG=0',
             '-I', root / DRIVER / 'inc', '-I', root / SRC / 'RVMSIS']
    with tempfile.TemporaryDirectory(prefix='fmh-ch592-adc-bench-') as name:
        tmp = Path(name)
        guard = subprocess.run([str(x) for x in [cc, *flags, '-c', APP[0], '-o', tmp/'guard.o']],
                               capture_output=True, text=True)
        if guard.returncode == 0 or 'Explicit ADC bench opt-in required' not in guard.stderr:
            raise ValueError('ADC bench opt-in guard was not observed')
        objects = []
        for source in (*APP, *(root / p for p in VENDOR)):
            obj = tmp / (source.stem + '.o')
            run([cc, *flags, '-DFMH_CH592_ADC_BENCH=1', '-DFMH_CH592_ADC_DIAGNOSTIC=1',
                 '-c', source, '-o', obj])
            verify_object(obj)
            objects.append(obj)
        elf = tmp / 'adc_bench.elf'
        run([cc, *target, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
             '-T', root / LINKER, '-Wl,--gc-sections,--print-memory-usage',
             *objects, root / LIBRARY, '-lm', '-o', elf])
        inspect(elf, nm)
        run([size, elf])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sdk-root', type=Path, required=True)
    p.add_argument('--cc', required=True)
    p.add_argument('--size', required=True)
    p.add_argument('--nm', required=True)
    args = p.parse_args()
    build(args.sdk_root, args.cc, args.size, args.nm)


if __name__ == '__main__':
    main()
