#!/usr/bin/env python3
"""Compile declarations from the external CH592 SDK; never link or flash."""
import argparse
import os
from pathlib import Path
import subprocess

SDK_REVISION = 'd839fa17492cc62d29eef2d2b7e44a6725a23e32'
HEADER = Path('EVT/EXAM/BLE/LIB/CH59xBLE_LIB.h')


def assert_pinned_checkout(root):
    revision = subprocess.check_output(
        ['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != SDK_REVISION:
        raise ValueError(f'Expected SDK revision {SDK_REVISION}, found {revision}')
    subprocess.run(['git', '-C', str(root), 'ls-files', '--error-unmatch', HEADER.as_posix()],
                   check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', '-C', str(root), 'diff', '--quiet', 'HEAD', '--', HEADER.as_posix()],
                   check=True)


def check_header(header, compiler):
    header = header.resolve(strict=True)
    if header.name != HEADER.name:
        raise ValueError(f'Expected header named {HEADER.name}')
    source = Path(__file__).with_name('sdk_probe.c')
    subprocess.run([compiler, '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                    '-isystem', str(header.parent), '-fsyntax-only', str(source)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--sdk-root', type=Path, help='External Git checkout at pinned SDK revision')
    inputs.add_argument('--header-only', type=Path, help='Diagnostic only; does not verify SDK Git revision')
    parser.add_argument('--cc', default=os.environ.get('CC', 'gcc'), help='GCC-compatible compiler executable')
    args = parser.parse_args()
    if args.sdk_root:
        assert_pinned_checkout(args.sdk_root)
        header = args.sdk_root / HEADER
        print(f'Checked SDK Git revision {SDK_REVISION}', flush=True)
    else:
        header = args.header_only
        print('Diagnostic header-only check: SDK revision not verified locally', flush=True)
    check_header(header, args.cc)
    print('PASS: CH592 SDK declarations compile. No target firmware or runtime validation.')


if __name__ == '__main__':
    main()
