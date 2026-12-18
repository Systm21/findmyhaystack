#!/usr/bin/env python3
"""Check an opt-in neutral CH592 BLE lab module against pinned declarations.

Only a relocatable WCH object and host-side mock executable in disposable
temporary storage. Never links an SDK archive, flashes, or exports an image.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_ble_example import (
    BLE, require_clean_inputs, run, output, symbol_names, verify_object,
)

HERE = Path(__file__).resolve().parent
MODULE = HERE / 'wch_ble_lab_diagnostic.c'
TEST = HERE / 'tests/test_wch_ble_lab_diagnostic.c'
SCENARIOS = (
    'success', 'cancel', 'no-deadline', 'deadline-before-ready',
    'cancel-before-ready', 'cancel-before-begin', 'enable-rejected',
    'disable-rejected', 'confirm-timeout', 'confirm-timer-rejected',
    'late-active', 'readback-rejected', 'schedule-rejected', 'auto-expired',
)
ALLOWED_REFERENCES = {
    'GAPRole_BroadcasterInit', 'GAPRole_BroadcasterStartDevice',
    'GAPRole_GetParameter', 'GAPRole_SetParameter', 'GAP_SetParamValue',
    'TMOS_ProcessEventRegister', 'tmos_msg_deallocate', 'tmos_msg_receive',
    'tmos_set_event', 'tmos_start_task',
}


def build(root, cc, nm, size, host_cc):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    sdk_include = root / BLE / 'LIB'
    with tempfile.TemporaryDirectory(prefix='fmh-ch592-neutral-ble-') as name:
        tmp = Path(name)
        host = tmp / 'lab_mock'
        run([host_cc, '-std=gnu99', '-Wall', '-Wextra', '-Werror', '-pedantic',
             '-fsanitize=undefined', '-fno-sanitize-recover=all',
             '-DFMH_CH592_NEUTRAL_BLE_LAB=1', '-I', sdk_include,
             MODULE, TEST, '-o', host])
        for case in SCENARIOS:
            run([host, case])

        target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
        flags = [*target, '-std=gnu99', '-Os', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-fno-common',
                 '-Werror=attributes', '-Werror=implicit-function-declaration',
                 '-I', sdk_include, '-c', MODULE]
        obj = tmp / 'neutral_ble_lab.o'
        # Default compilation must fail specifically because opt-in is absent.
        blocked = subprocess.run([str(x) for x in [cc, *flags, '-o', obj]],
                                 text=True, capture_output=True)
        if blocked.returncode == 0 or 'Explicit opt-in required' not in blocked.stderr:
            raise ValueError('Missing expected compile-time opt-in rejection')
        run([cc, *flags, '-DFMH_CH592_NEUTRAL_BLE_LAB=1', '-o', obj])
        verify_object(obj)
        refs = symbol_names(output([nm, '-u', obj]))
        if refs != ALLOWED_REFERENCES:
            raise ValueError(f'Unexpected linked API surface: {sorted(refs ^ ALLOWED_REFERENCES)}')
        run([size, obj])

    print('PASS: neutral opt-in lab object and synthetic mock scenarios. '
          'No SDK executable, RF transmission, or hardware qualification.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-root', type=Path, required=True)
    parser.add_argument('--cc', required=True, help='WCH-capable GCC executable')
    parser.add_argument('--size', required=True, help='Matching binutils size executable')
    parser.add_argument('--nm', required=True, help='Matching binutils nm executable')
    parser.add_argument('--host-cc', default='gcc')
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.nm, args.size, args.host_cc)


if __name__ == '__main__':
    main()
