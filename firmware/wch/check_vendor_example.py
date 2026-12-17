#!/usr/bin/env python3
"""Compile/link the pinned WCH PWM example; do not generate or flash an image."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from check_sdk import assert_pinned_checkout

EXAM = Path('EVT/EXAM')
SRC = EXAM / 'SRC'
DEMO = EXAM / 'PWMX/PWMX_8Bit'
DRIVER = SRC / 'StdPeriphDriver'
# Unchanged vendor example, startup and necessary peripheral source modules.
SOURCES = (
    DEMO / 'src/Main.c', SRC / 'Startup/startup_CH592.S',
    SRC / 'RVMSIS/core_riscv.c',
    *(DRIVER / name for name in ('CH59x_sys.c', 'CH59x_clk.c',
                                'CH59x_gpio.c', 'CH59x_pwm.c',
                                'CH59x_uart0.c', 'CH59x_uart1.c')),
)
LINKER = SRC / 'Ld/Link.ld'
LIBRARY = DRIVER / 'libISP592.a'
PROJECT = DEMO / 'PWMX_8Bit.wvproj'


def run(cmd):
    subprocess.run([str(x) for x in cmd], check=True)


def require_clean_inputs(root):
    assert_pinned_checkout(root)
    for path in (*SOURCES, LINKER, LIBRARY, PROJECT):
        if not (root / path).is_file():
            raise FileNotFoundError(path)
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    # Check the whole driver/include tree, not just the compiled source files.
    for path in (SRC, DEMO):
        status = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain',
                                          '--untracked-files=all', '--', path.as_posix()], text=True)
        if status.strip():
            raise ValueError(f'VENDOR SDK source tree is not clean: {path}')


def build(root, cc, size):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    run([cc, '--version'])
    # Use standard instruction subsets, retain the SDK's WCH fast-interrupt
    # attribute and linker script. No INT_SOFT or interrupt remapping.
    target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
    flags = [*target, '-std=gnu99', '-Os', '-fsigned-char', '-ffunction-sections',
             '-fdata-sections', '-fno-common', '-Werror=attributes', '-DDEBUG=0',
             '-I', root / DRIVER / 'inc', '-I', root / SRC / 'RVMSIS']
    with tempfile.TemporaryDirectory(prefix='fmh-wch-example-') as tmp_name:
        tmp = Path(tmp_name)
        # Fail explicitly if the selected GCC cannot implement the required
        # WCH interrupt ABI. This object is never linked into the example.
        abi_probe = tmp / 'fast_interrupt.c'
        abi_probe.write_text('__attribute__((interrupt("WCH-Interrupt-fast"))) '
                             'void probe_handler(void) {}\n')
        run([cc, *target, '-Werror=attributes', '-c', abi_probe, '-o', tmp / 'abi.o'])
        objects = []
        for path in SOURCES:
            obj = tmp / (path.stem + '.o')
            run([cc, *flags, '-c', root / path, '-o', obj])
            objects.append(obj)
        elf = tmp / 'vendor_pwm.elf'
        run([cc, *target, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
             '-T', root / LINKER, '-Wl,--gc-sections,--print-memory-usage',
             f'-Wl,-Map={tmp / "vendor_pwm.map"}', *objects,
             '-L', root / DRIVER, '-lISP592', '-lm', '-o', elf])
        with elf.open('rb') as binary:
            header = binary.read(52)
        if (len(header) != 52 or header[:6] != b'\x7fELF\x01\x01' or
                struct.unpack_from('<HH', header, 16) != (2, 243)):
            raise ValueError('Expected little-endian executable RV32 ELF')
        run([size, elf])
    print('PASS: unchanged non-network vendor example compiled and linked. No binary exported or flashed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-root', type=Path, required=True)
    parser.add_argument('--cc', required=True, help='WCH-capable GCC executable')
    parser.add_argument('--size', required=True, help='Matching binutils size executable')
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.size)


if __name__ == '__main__':
    main()
