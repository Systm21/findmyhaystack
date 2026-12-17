#!/usr/bin/env python3
"""Compile the shared C core to RV32 relocatable objects; never link or flash."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / 'firmware/nrf5x'
SOURCES = (
    'main.c', 'openhaystack.c', 'findhub.c', 'fmdn_eid.c',
    'third_party/micro-ecc/uECC.c', 'third_party/tiny-aes/aes.c',
)
# Same protocol and crypto configuration as the existing Nordic build,
# except for selecting the portable 32-bit implementation on RV32.
DEFINES = (
    'FMH_EXTERNAL_MAIN', 'uECC_PLATFORM=uECC_arch_other', 'uECC_WORD_SIZE=4',
    'uECC_ENABLE_VLI_API=1', 'uECC_OPTIMIZATION_LEVEL=1',
    'uECC_SUPPORT_COMPRESSED_POINT=0', 'uECC_SUPPORTS_secp192r1=0',
    'uECC_SUPPORTS_secp224r1=0', 'uECC_SUPPORTS_secp256r1=0',
    'uECC_SUPPORTS_secp256k1=0', 'AES256=1', 'CBC=0', 'CTR=0',
)


def verify_rv32_object(path):
    with path.open('rb') as f:
        header = f.read(52)
    # ELF32, little-endian, relocatable (ET_REL), RISC-V (EM_RISCV).
    if len(header) != 52 or header[:6] != b'\x7fELF\x01\x01':
        raise ValueError(f'{path.name}: not a little-endian ELF32 object')
    if struct.unpack_from('<HH', header, 16) != (1, 243):
        raise ValueError(f'{path.name}: not a relocatable RISC-V object')


def build(compiler, size, specs=None):
    flags = ['-march=rv32imac', '-mabi=ilp32', '-std=gnu99', '-Os',
             '-ffreestanding', '-ffunction-sections', '-fdata-sections',
             '-fno-strict-aliasing', '-fshort-enums', '-Wall', '-Werror',
             '-Wno-attributes', '-fstack-usage']
    if specs:
        flags.append(f'--specs={specs}')
    flags += [f'-D{define}' for define in DEFINES]
    flags += [f'-I{CORE / subdir}' for subdir in ('.', 'third_party/micro-ecc', 'third_party/tiny-aes')]
    subprocess.run([compiler, '--version'], check=True)
    with tempfile.TemporaryDirectory(prefix='fmh-rv32-') as tmp:
        objects = []
        for source in SOURCES:
            obj = Path(tmp) / (Path(source).stem + '.o')
            subprocess.run([compiler, *flags, '-c', str(CORE / source), '-o', str(obj)], check=True)
            verify_rv32_object(obj)
            objects.append(str(obj))
        subprocess.run([size, *objects], check=True)
        for obj in objects:
            usage = Path(obj).with_suffix('.su')
            if usage.exists():
                rows = [line.rsplit('\t', 2) for line in usage.read_text().splitlines()]
                frames = [(int(row[1]), row[0], row[2]) for row in rows
                          if len(row) == 3 and row[1].isdigit()]
                if frames:
                    count, function, kind = max(frames)
                    print(f'{Path(obj).name}: largest reported individual frame {count} bytes ({kind}, {function})')
        print('Individual frame sizes do not include the full call chain or SDK stack usage.')
    print(f'PASS: {len(SOURCES)} RV32 objects verified. Object sizes are not linked firmware sizes.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cc', default='riscv64-unknown-elf-gcc')
    parser.add_argument('--size', default='riscv64-unknown-elf-size')
    parser.add_argument('--specs', help='Optional C library specs, e.g. picolibc.specs')
    args = parser.parse_args()
    build(args.cc, args.size, args.specs)


if __name__ == '__main__':
    main()
