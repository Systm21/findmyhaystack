#!/usr/bin/env python3
"""Offline preflight for an authorized local Renesas SDK6 checkout.

Only identifies documented example directories and Keil project files. Does
not acquire SDK, verify version, run proprietary scripts or build/flash.
"""
import argparse
import hashlib
from pathlib import Path
import re

EXAMPLE_ROOT = Path("projects/target_apps/peripheral_examples")
DOCUMENTED_EXAMPLES = (
    "blinky",
    "timer0/timer0_general",
    "adc/batt_lvl",
    "spi/spi_flash",
)


def inspect(root):
    root = root.resolve(strict=True)
    results = {}
    for rel in DOCUMENTED_EXAMPLES:
        directory = root / EXAMPLE_ROOT / rel
        if not directory.is_dir() or not directory.resolve().is_relative_to(root):
            raise ValueError(f"Missing or external SDK example directory: {rel}")
        projects = []
        for candidate in sorted(directory.rglob("*.uvprojx")):
            if candidate.is_file() and candidate.resolve().is_relative_to(root):
                projects.append(candidate.relative_to(root).as_posix())
        if not projects:
            raise ValueError(f"No Keil .uvprojx project found under {rel}")
        results[rel] = projects
    return results


def verify_archive(path, expected):
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        raise ValueError("Expected SHA-256 must contain exactly 64 hexadecimal digits")
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    if sha.hexdigest() != expected.lower():
        raise ValueError("SDK archive SHA-256 differs from supplied value")
    return sha.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--expected-sha256")
    args = parser.parse_args()
    if bool(args.archive) != bool(args.expected_sha256):
        parser.error("--archive and --expected-sha256 must be supplied together")
    if args.archive:
        checksum = verify_archive(args.archive, args.expected_sha256)
        print(f"Archive matches caller-supplied SHA-256: {checksum}")
        print("Checksum does not prove manufacturer provenance or correspondence to extracted tree.")
    for example, projects in inspect(args.sdk_root).items():
        print(f"{example}: {', '.join(projects)}")
    print("PASS documented SDK6 example layout only. Version, license and SDK build remain unverified.")


if __name__ == "__main__":
    main()
