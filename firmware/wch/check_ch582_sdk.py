#!/usr/bin/env python3
"""Check external CH583 SDK's CH58x declarations for CH582 candidate review.

This is not a CH582 binary, target ABI check or silicon-qualification test.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

SDK_REVISION = "bd508ad7ceed48377619837051412a651952857f"
HEADER = Path("EVT/EXAM/BLE/LIB/CH58xBLE_LIB.h")
HEADER_BLOB = "e28e94c55be6297be4872aae65b0e76d883a25a5"


def git_blob_id(data):
    # Git SHA-1 object format, used to identify the pinned external header.
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def assert_pinned_checkout(root):
    root = root.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != SDK_REVISION:
        raise ValueError(f"Expected openwch/ch583 revision {SDK_REVISION}, found {revision}")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", HEADER.as_posix()],
        check=True, stdout=subprocess.DEVNULL,
    )
    subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", "HEAD", "--", HEADER.as_posix()],
        check=True,
    )
    return root / HEADER


def check_header(header, compiler):
    header = header.resolve(strict=True)
    if header.name != HEADER.name:
        raise ValueError(f"Expected case-sensitive header named {HEADER.name}")
    actual = git_blob_id(header.read_bytes())
    if actual != HEADER_BLOB:
        raise ValueError(f"Pinned header blob mismatch: {actual} (expected {HEADER_BLOB})")
    source = Path(__file__).with_name("ch582_sdk_probe.c")
    subprocess.run(
        [compiler, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
         "-isystem", str(header.parent), "-fsyntax-only", str(source)],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--sdk-root", type=Path, help="External openwch/ch583 checkout at pinned revision")
    inputs.add_argument("--header-only", type=Path, help="Diagnostic: verify pinned header blob, not checkout")
    parser.add_argument("--cc", default=os.environ.get("CC", "gcc"), help="GCC-compatible executable")
    args = parser.parse_args()
    if args.sdk_root:
        header = assert_pinned_checkout(args.sdk_root)
        print(f"Checked openwch/ch583 Git revision {SDK_REVISION}", flush=True)
    else:
        header = args.header_only
        print("Header-only diagnostic: no SDK checkout verified", flush=True)
    check_header(header, args.cc)
    print("PASS: pinned CH58x SDK declarations match probe. CH582 target hardware, ABI, and runtime remain unverified.")


if __name__ == "__main__":
    main()
