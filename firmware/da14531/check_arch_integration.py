#!/usr/bin/env python3
"""Host self-test or generic Cortex-M0+ freestanding link check, never flash/run ARM."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

FIXTURE_START = 0x70000000
FIXTURE_END = FIXTURE_START + 64 * 1024
PT_LOAD = 1


def validate_fixture_elf(data):
    """Check linked ELF structure without trusting output filenames or readelf prose."""
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError("Expected little-endian ELF32 version 1")
    (kind, machine, version, entry, phoff, _shoff, flags, ehsize,
     phsize, phnum, _shsize, _shnum, _shstr) = struct.unpack_from("<HHIIIIIHHHHHH", data, 16)
    if kind != 2 or machine != 40 or version != 1 or flags & 0xFF000000 != 0x05000000:
        raise ValueError("Expected linked ARM EABI5 executable")
    if ehsize != 52 or phsize != 32 or phnum == 0 or phoff < ehsize or phoff + phsize * phnum > len(data):
        raise ValueError("Malformed ELF program header table")
    if not entry & 1:
        raise ValueError("Expected Thumb-mode entry")
    load_count = 0
    for i in range(phnum):
        tag, offset, vaddr, paddr, filesize, memsize, access, _align = struct.unpack_from(
            "<IIIIIIII", data, phoff + i * phsize)
        if tag != PT_LOAD:
            continue
        load_count += 1
        if not (FIXTURE_START <= vaddr < FIXTURE_END and
                vaddr + memsize <= FIXTURE_END and paddr == vaddr and
                0 < filesize == memsize and offset + filesize <= len(data) and
                access == 5 and vaddr <= (entry & ~1) < vaddr + memsize):
            raise ValueError("Unexpected synthetic link segment, entry or writable data")
    if load_count != 1:
        raise ValueError("Expected exactly one synthetic R/X load segment")


def validate_arm_metadata(attributes, symbols):
    if not re.search(r"^\s*Tag_CPU_arch:\s*v6S?-M\s*$", attributes, re.MULTILINE):
        raise ValueError("Expected ARMv6-M attributes")
    if not re.search(r"^\s*Tag_THUMB_ISA_use:\s*Thumb-1\s*$", attributes, re.MULTILINE):
        raise ValueError("Expected Thumb-1 attributes")
    if re.search(r"^\s*Tag_ABI_VFP_args:\s*VFP registers", attributes, re.MULTILINE):
        raise ValueError("Unexpected hard-float calling convention")
    # Symbol table entry 0 is the conventional undefined null symbol.
    if re.search(r"^\s*[1-9][0-9]*:.*\bUND\b", symbols, re.MULTILINE):
        raise ValueError("Unexpected unresolved symbol")


def check(host, cc, readelf, platform):
    here = Path(__file__).resolve().parent
    sources = [here / "arch_selftest.c", platform / "tick_deadline.c", platform / "power_lease.c"]
    if not all(src.is_file() for src in sources):
        raise ValueError("Missing portable logic sources")
    common = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-lto",
              "-I", str(platform), *map(str, sources)]
    with tempfile.TemporaryDirectory(prefix="fmh-arch-fixture-") as tmp:
        if host:
            exe = Path(tmp) / "host-selftest"
            subprocess.run([cc, "-DFMH_ARCH_HOST_TEST", *common, "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
            print("PASS host-executed portable timer/power lease self-test.")
        else:
            target = subprocess.check_output([cc, "-dumpmachine"], text=True).strip()
            if target != "arm-none-eabi":
                raise ValueError(f"Expected arm-none-eabi compiler; got {target!r}")
            exe = Path(tmp) / "link-fixture.elf"
            subprocess.run([
                cc, "-mcpu=cortex-m0plus", "-mthumb", "-mfloat-abi=soft",
                "-ffreestanding", "-fno-builtin", "-fno-unwind-tables",
                "-fno-asynchronous-unwind-tables", "-nostdlib", *common,
                str(here / "arch_fixture_memory.c"),
                "-Wl,--no-undefined", "-T", str(here / "arch_fixture.ld"),
                "-o", str(exe), "-lgcc",
            ], check=True)
            validate_fixture_elf(exe.read_bytes())
            attr = subprocess.check_output([readelf, "-A", str(exe)], text=True)
            sym = subprocess.check_output([readelf, "-Ws", str(exe)], text=True)
            validate_arm_metadata(attr, sym)
            print("PASS Cortex-M0+ generic freestanding link-fixture checks (not executed).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", action="store_true", help="Run the portable test on the host")
    parser.add_argument("--cc", help="Compiler executable")
    parser.add_argument("--readelf", default="arm-none-eabi-readelf")
    parser.add_argument("--platform-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "platform")
    args = parser.parse_args()
    check(args.host, args.cc or ("cc" if args.host else "arm-none-eabi-gcc"),
          args.readelf, args.platform_dir.resolve())


if __name__ == "__main__":
    main()
