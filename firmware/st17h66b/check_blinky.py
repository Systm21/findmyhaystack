#!/usr/bin/env python3
"""Developer-only qualification of a pinned external, non-radio LED example.

No source copied into this repository; temporary objects/ELF only. Never
invokes the external Makefile, flasher, prebuilt files or target program.
This is ST17H66 family evidence, not ST17H66B support.
"""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile

BLINKY_REV = "00a3a7d29815ff98f797ec6ed643e9563ac196e6"
CMSIS_REV = "2b7495b8535bdcb306dac29b9ded4cfb679d7e5c"
SOURCE_BLOBS = {
    "main.c": "80014193600895919518c6f31f191fad0fdc1d9d",
    "Makefile": "2e28cf1b942125c9faba037c600197dbeb08460a",
    "st17h66.ld": "35eea4fa148c2c3719c687ad84d547a1275f7dbe",
    "bb_rom_sym_m0.gcc": "6798991ec7d1fdf0114f0f72a761950a3bcd79c5",
}
CODE_MIN, CODE_END = 0x1FFF1838, 0x1FFF3778
RAM_MIN, RAM_END = 0x1FFF8000, 0x1FFFA000


def output(*args):
    return subprocess.check_output([str(a) for a in args], text=True)


def checked_root(root, revision):
    root = root.resolve(strict=True)
    if output("git", "-C", root, "rev-parse", "HEAD").strip() != revision:
        raise ValueError("Unexpected external checkout revision")
    if output("git", "-C", root, "status", "--porcelain", "--untracked-files=all").strip():
        raise ValueError("External checkout not clean")
    return root


def verify_sources(root):
    for name, expected in SOURCE_BLOBS.items():
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing or linked build input: " + name)
        data = p.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != expected:
            raise ValueError("Unexpected source content: " + name)


def check_elf_header(data, executable):
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError("Expected little-endian ELF32")
    kind, machine, version, entry = struct.unpack_from("<HHII", data, 16)
    if (kind, machine, version) != (2 if executable else 1, 40, 1):
        raise ValueError("Unexpected ELF type or ARM architecture")
    if executable and not CODE_MIN <= (entry & ~1) < CODE_END:
        raise ValueError("Entry outside reference example's code region")


def check_section_layout(elf, objdump):
    lines = output(objdump, "-h", elf).splitlines()
    sections = {}
    for line in lines:
        fields = line.split()
        if len(fields) >= 7 and fields[0].isdigit():
            sections[fields[1]] = tuple(int(v, 16) for v in fields[2:5])
    if ".text" not in sections:
        raise ValueError("Missing text section")
    size, vma, lma = sections[".text"]
    if not (size and CODE_MIN <= vma < vma + size <= CODE_END and
            CODE_MIN <= lma < lma + size <= CODE_END):
        raise ValueError("Reference text outside linker region")
    for name in (".data", ".bss"):
        if name in sections:
            size, vma, lma = sections[name]
            if size and not RAM_MIN <= vma < vma + size <= RAM_END:
                raise ValueError("Reference RAM section outside linker region")
            if name == ".data" and size and not CODE_MIN <= lma < lma + size <= CODE_END:
                raise ValueError("Reference data initializer outside code region")


def build(example, cmsis):
    example = checked_root(example, BLINKY_REV)
    cmsis = checked_root(cmsis, CMSIS_REV)
    verify_sources(example)
    cc, objdump, nm = "arm-none-eabi-gcc", "arm-none-eabi-objdump", "arm-none-eabi-nm"
    print(output(cc, "--version").splitlines()[0])
    common = ["-mcpu=cortex-m0", "-mthumb", "-mthumb-interwork"]
    includes = ["-I" + str(cmsis / "Device/ARM/ARMCM0/Include"),
                "-I" + str(cmsis / "CMSIS/Core/Include")]
    with tempfile.TemporaryDirectory(prefix="fmh-st17-blinky-") as tmp:
        obj, elf = Path(tmp) / "main.o", Path(tmp) / "blinky.elf"
        subprocess.run([cc, *common, "-W", "-Wall", "-std=gnu99", "-O3",
                        "-Wno-parentheses", "-fdata-sections", "-ffunction-sections",
                        "-funsigned-char", "-funsigned-bitfields", *includes,
                        "-c", str(example / "main.c"), "-o", str(obj)], check=True)
        check_elf_header(obj.read_bytes(), False)
        subprocess.run([cc, *common, "-Wl,--gc-sections",
                        "-Wl,--script=" + str(example / "st17h66.ld"),
                        "-Wl,--just-symbols=" + str(example / "bb_rom_sym_m0.gcc"),
                        str(obj), "-o", str(elf)], check=True)
        check_elf_header(elf.read_bytes(), True)
        check_section_layout(elf, objdump)
        undefined = output(nm, "-u", elf)
        if any(line.split()[:1] == ["U"] for line in undefined.splitlines()):
            raise ValueError("Unresolved strong symbol")
        print(output("arm-none-eabi-size", elf))
        print(output("arm-none-eabi-readelf", "-A", elf))
    print("PASS external reference LED example compile/link (not executed)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blinky", required=True, type=Path)
    parser.add_argument("--cmsis", required=True, type=Path)
    args = parser.parse_args()
    build(args.blinky, args.cmsis)
