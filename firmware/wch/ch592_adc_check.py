#!/usr/bin/env python3
"""Check integrated one-shot ADC diagnostics using mocks + pinned SDK objects."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_vendor_example import DRIVER, SRC, require_clean_inputs, run
from check_ble_example import output, symbol_names, verify_object

HERE = Path(__file__).resolve().parent
MODULE = HERE / 'ch592_adc_diagnostic.c'
SOURCES = (MODULE, HERE / 'wch_battery_lab.c', HERE / 'wch_battery.c')
TEST = HERE / 'ch592_adc_diagnostic_test.c'
CASES = ('calibrated', 'raw-min-delay', 'raw-max-delay', 'clipped',
         'unstable', 'busy', 'timeout', 'missing-eoc')
SDK_REFS = {'ADC_InterBATSampInit', 'mDelaymS'}
C_RUNTIME = {'memset', 'memcpy'}


def build(root, cc, size, nm, host_cc):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    with tempfile.TemporaryDirectory(prefix='fmh-ch592-adcdiag-') as name:
        tmp = Path(name)
        host = tmp / 'adcdiag_mock'
        optin = '-DFMH_CH592_ADC_DIAGNOSTIC=1'
        run([host_cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic',
             '-fsanitize=undefined', '-fno-sanitize-recover=all', optin,
             '-include', HERE / 'ch592_adc_mock.h',
             '-I', HERE / 'tests/fake_sdk', *SOURCES, TEST, '-o', host])
        for case in CASES:
            run([host, case])

        target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
        flags = [*target, '-std=gnu11', '-Os', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-fno-common',
                 '-Wall', '-Wextra', '-Werror',
                 '-isystem', root / DRIVER / 'inc',
                 '-isystem', root / SRC / 'RVMSIS']
        guard = subprocess.run([str(x) for x in
                                [cc, *flags, '-c', MODULE, '-o', tmp / 'guard.o']],
                               text=True, capture_output=True)
        if guard.returncode == 0 or 'Explicit CH592 ADC diagnostic opt-in required' not in guard.stderr:
            raise ValueError('Expected opt-in guard was not observed')
        objects = []
        for source in SOURCES:
            obj = tmp / (source.stem + '.o')
            run([cc, *flags, optin, '-c', source, '-o', obj])
            verify_object(obj)
            objects.append(obj)
        aggregate = tmp / 'adcdiag.rel.o'
        run([cc, *target, '-r', '-nostdlib', *objects, '-o', aggregate])
        verify_object(aggregate)
        references = symbol_names(output([nm, '-u', aggregate]))
        if not SDK_REFS <= references or not references <= SDK_REFS | C_RUNTIME:
            raise ValueError(f'Unexpected diagnostic SDK references: {sorted(references)}')

        # Validate function providers against unchanged pinned vendor objects,
        # without linking a device executable or proprietary SDK archive.
        vendor_flags = [*target, '-std=gnu99', '-Os', '-fsigned-char',
                        '-ffunction-sections', '-fdata-sections', '-fno-common',
                        '-Werror=attributes', '-DDEBUG=0',
                        '-I', root / DRIVER / 'inc',
                        '-I', root / SRC / 'RVMSIS']
        providers = set()
        for filename in ('CH59x_adc.c', 'CH59x_sys.c'):
            path = DRIVER / filename
            run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
            obj = tmp / (Path(filename).stem + '.o')
            run([cc, *vendor_flags, '-c', root / path, '-o', obj])
            verify_object(obj)
            providers.update(symbol_names(output([nm, '-g', '--defined-only', obj])))
        if not SDK_REFS <= providers:
            raise ValueError(f'Missing expected pinned vendor providers: {sorted(SDK_REFS - providers)}')
        run([size, aggregate])
    print('PASS: standalone diagnostic mocks and SDK compile-only integration; no executable or hardware qualification.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-root', type=Path, required=True)
    parser.add_argument('--cc', required=True)
    parser.add_argument('--size', required=True)
    parser.add_argument('--nm', required=True)
    parser.add_argument('--host-cc', default='gcc')
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.size, args.nm, args.host_cc)


if __name__ == '__main__':
    main()
