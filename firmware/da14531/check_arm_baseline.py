#!/usr/bin/env python3
"""Compile a freestanding Cortex-M0+ object; never link, flash or run it."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

EM_ARM = 40
ET_REL = 1
ARM_EABI_VERSION_MASK = 0xff000000
ARM_EABI_VERSION5 = 0x05000000


def validate_header(data):
    if len(data) < 52 or data[:6] != b"\x7fELF\x01\x01":
        raise ValueError("Expected little-endian ELF32")
    file_type, machine = struct.unpack_from("<HH", data, 16)
    if file_type != ET_REL or machine != EM_ARM:
        raise ValueError("Expected relocatable ARM object, not executable or other ISA")
    flags = struct.unpack_from("<I", data, 36)[0]
    if flags & ARM_EABI_VERSION_MASK != ARM_EABI_VERSION5:
        raise ValueError("Expected ARM EABI version 5")


def validate_attributes(text):
    if not re.search(r"^\s*Tag_CPU_arch:\s*v6S?-M\s*$", text, re.MULTILINE):
        raise ValueError("Missing or unexpected ARMv6-M CPU architecture attribute")
    if not re.search(r"^\s*Tag_THUMB_ISA_use:\s*Thumb-1\s*$", text, re.MULTILINE):
        raise ValueError("Missing or unexpected Thumb-1 ISA attribute")
    if re.search(r"^\s*Tag_ABI_VFP_args:\s*VFP registers", text, re.MULTILINE):
        raise ValueError("Unexpected hard-float calling convention")


def check(cc, readelf):
    target = subprocess.check_output([cc, "-dumpmachine"], text=True).strip()
    if target != "arm-none-eabi":
        raise ValueError(f"Expected arm-none-eabi compiler, got {target!r}")
    version = subprocess.check_output([cc, "--version"], text=True).splitlines()[0]
    print(version)
    probe = Path(__file__).with_name("arm_abi_probe.c")
    with tempfile.TemporaryDirectory(prefix="fmh-da14531-abi-") as tmp:
        obj = Path(tmp) / "probe.o"
        subprocess.run(
            [cc, "-mcpu=cortex-m0plus", "-mthumb", "-mfloat-abi=soft",
             "-ffreestanding", "-fno-builtin", "-std=c11", "-Os",
             "-Wall", "-Wextra", "-Werror", "-c", str(probe), "-o", str(obj)],
            check=True,
        )
        with obj.open("rb") as stream:
            validate_header(stream.read(52))
        attributes = subprocess.check_output([readelf, "-A", str(obj)], text=True)
        validate_attributes(attributes)
        print(attributes.strip())
    print("PASS generic Cortex-M0+ compile/ABI check (no SDK, link, hardware or RF claim).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="arm-none-eabi-gcc")
    parser.add_argument("--readelf", default="arm-none-eabi-readelf")
    args = parser.parse_args()
    check(args.cc, args.readelf)


if __name__ == "__main__":
    main()
