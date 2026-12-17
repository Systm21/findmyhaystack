#!/usr/bin/env python3
"""Qualify unchanged SDK Broadcaster translation units; never generate an image."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from check_sdk import assert_pinned_checkout

EXAM = Path('EVT/EXAM')
SRC = EXAM / 'SRC'
BLE = EXAM / 'BLE'
DEMO = BLE / 'Broadcaster'
DRIVER = SRC / 'StdPeriphDriver'
PROJECT = DEMO / '.cproject'
LIBRARY = BLE / 'LIB/LIBCH59xBLE.a'  # The pinned SDK uses uppercase LIB on disk.
SOURCES = (
    DEMO / 'APP/broadcaster_main.c',
    DEMO / 'APP/broadcaster.c',
    DEMO / 'Profile/devinfoservice.c',
)
INCLUDES = (
    SRC / 'Startup',
    DEMO / 'APP/include',
    DEMO / 'Profile/include',
    DRIVER / 'inc',
    BLE / 'HAL/include',
    SRC / 'Ld',
    BLE / 'LIB',
    SRC / 'RVMSIS',
)
# These are external calls used by the stock example, not new radio procedures.
REQUIRED_API = {
    'TMOS_SystemProcess', 'TMOS_ProcessEventRegister',
    'GAPRole_BroadcasterInit', 'GAPRole_BroadcasterStartDevice',
    'GAPRole_SetParameter', 'GAP_SetParamValue',
}


def run(cmd):
    subprocess.run([str(x) for x in cmd], check=True)


def output(cmd):
    return subprocess.check_output([str(x) for x in cmd], text=True)


def require_clean_inputs(root):
    assert_pinned_checkout(root)
    for path in (*SOURCES, PROJECT, LIBRARY):
        if not (root / path).is_file():
            raise FileNotFoundError(path)
        # Ensure all exact compiler inputs are present in the pinned tree.
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    for path in INCLUDES:
        if not (root / path).is_dir():
            raise NotADirectoryError(path)
    for path in (SRC, DEMO, BLE / 'HAL', BLE / 'LIB'):
        status = output(['git', '-C', root, 'status', '--porcelain',
                         '--untracked-files=all', '--', path])
        if status.strip():
            raise ValueError(f'VENDOR SDK source tree is not clean: {path}')


def verify_object(path):
    with path.open('rb') as binary:
        header = binary.read(52)
    # ELF32 little-endian relocatable object, EM_RISCV (not an executable).
    if (len(header) != 52 or header[:6] != b'\x7fELF\x01\x01' or
            struct.unpack_from('<HH', header, 16) != (1, 243)):
        raise ValueError(f'Expected an ELF32 RISC-V relocatable object: {path.name}')


def symbol_names(nm_output):
    # GNU nm uses "address type name" (defined) or "U name" (undefined).
    # Skip member headers from archive output.
    return {line.split()[-1] for line in nm_output.splitlines()
            if len(line.split()) >= 2 and not line.endswith(':')}


def build(root, cc, size, nm):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    run([cc, '--version'])
    target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
    # Preserve stock project preprocessor settings, WCH ABI, GNU99,
    # and size-oriented optimization. No device/address/payload customization.
    flags = [*target, '-std=gnu99', '-Os', '-fsigned-char', '-ffunction-sections',
             '-fdata-sections', '-fno-common', '-Werror=attributes',
             '-Werror=implicit-function-declaration', '-DDEBUG=1']
    for path in INCLUDES:
        flags.extend(['-I', root / path])

    with tempfile.TemporaryDirectory(prefix='fmh-wch-ble-example-') as name:
        tmp = Path(name)
        abi = tmp / 'fast_interrupt.c'
        abi.write_text('__attribute__((interrupt("WCH-Interrupt-fast"))) '
                       'void probe_handler(void) {}\n')
        run([cc, *target, '-Werror=attributes', '-c', abi, '-o', tmp / 'abi.o'])
        objects = []
        for source in SOURCES:
            obj = tmp / (source.stem + '.o')
            run([cc, *flags, '-c', root / source, '-o', obj])
            verify_object(obj)
            objects.append(obj)

        # A partial link catches duplicate definitions/incompatible input
        # objects, but leaves library/startup references unresolved. It never
        # links the proprietary BLE archive or makes an executable.
        aggregate = tmp / 'broadcaster.rel.o'
        run([cc, *target, '-r', '-nostdlib', *objects, '-o', aggregate])
        verify_object(aggregate)
        references = symbol_names(output([nm, '-u', aggregate]))
        if not REQUIRED_API <= references:
            raise ValueError(f'Missing expected SDK references: {sorted(REQUIRED_API - references)}')
        providers = symbol_names(output([nm, '-g', '--defined-only', root / LIBRARY]))
        if not REQUIRED_API <= providers:
            raise ValueError(f'Missing expected public archive symbols: {sorted(REQUIRED_API - providers)}')
        run([size, *objects, aggregate])

    print('PASS: unchanged SDK Broadcaster sources compiled and partially linked; '
          'required public archive symbols present. No executable, radio, or hardware validation.')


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
