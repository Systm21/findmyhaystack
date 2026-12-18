#!/usr/bin/env python3
"""Build the pinned CH583 SDK PWM demonstration in a temporary directory.

This verifies a CH58x-family compiler/linker path only, not CH582 hardware.
No radio libraries are compiled or linked. No binary is exported or flashed.
"""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

SDK_REVISION = "bd508ad7ceed48377619837051412a651952857f"
EXAM = Path("EVT/EXAM")
SRC = EXAM / "SRC"
DEMO = EXAM / "PWMX"
DRIVER = SRC / "StdPeriphDriver"
PROJECT = DEMO / ".cproject"
LINKER = SRC / "Ld/Link.ld"
LIBRARY = DRIVER / "libISP583.a"
SOURCES = (
    DEMO / "src/Main.c",
    SRC / "Startup/startup_CH583.S",
    SRC / "RVMSIS/core_riscv.c",
    *(DRIVER / name for name in (
        "CH58x_sys.c", "CH58x_clk.c", "CH58x_gpio.c", "CH58x_pwm.c",
        "CH58x_uart0.c", "CH58x_uart1.c",
    )),
)


def run(args):
    subprocess.run([str(x) for x in args], check=True)


def output(args):
    return subprocess.check_output([str(x) for x in args], text=True)


def require_clean_inputs(root):
    revision = output(["git", "-C", root, "rev-parse", "HEAD"]).strip()
    if revision != SDK_REVISION:
        raise ValueError(f"Expected openwch/ch583 revision {SDK_REVISION}, found {revision}")
    for path in (*SOURCES, PROJECT, LINKER, LIBRARY):
        if not (root / path).is_file():
            raise FileNotFoundError(path)
        run(["git", "-C", root, "ls-files", "--error-unmatch", path.as_posix()])
    for path in (SRC, DEMO):
        status = output(["git", "-C", root, "status", "--porcelain",
                         "--untracked-files=all", "--", path.as_posix()])
        if status.strip():
            raise ValueError(f"Vendor SDK inputs are not clean: {path}")


def verify_elf(path, kind):
    with path.open("rb") as binary:
        header = binary.read(52)
    # ELF32, little-endian, RISC-V (relocatable input or executable output).
    if (len(header) != 52 or header[:6] != b"\x7fELF\x01\x01" or
            struct.unpack_from("<HH", header, 16) != (kind, 243)):
        raise ValueError(f"Unexpected ELF class, type or machine: {path.name}")


def build(root, cc, size):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    run([cc, "--version"])
    # Match the SDK project's RV32IMAC/ILP32 settings with explicit modern
    # CSR and instruction-fence extensions, GNU99, and its DEBUG=1 choice.
    # Preserve the vendor fast interrupt ABI and startup/linker geometry.
    target = ["-march=rv32imac_zicsr_zifencei", "-mabi=ilp32"]
    flags = [*target, "-std=gnu99", "-Os", "-fsigned-char", "-ffunction-sections",
             "-fdata-sections", "-fno-common", "-Werror=attributes", "-DDEBUG=1",
             "-I", root / DRIVER / "inc", "-I", root / SRC / "RVMSIS"]
    with tempfile.TemporaryDirectory(prefix="fmh-ch58x-example-") as tmp_name:
        tmp = Path(tmp_name)
        abi = tmp / "fast_interrupt.c"
        abi.write_text('__attribute__((interrupt("WCH-Interrupt-fast"))) '
                       'void probe_handler(void) {}\n')
        run([cc, *target, "-Werror=attributes", "-c", abi, "-o", tmp / "abi.o"])
        objects = []
        for source in SOURCES:
            obj = tmp / f"{source.stem}.o"
            run([cc, *flags, "-c", root / source, "-o", obj])
            verify_elf(obj, 1)
            objects.append(obj)
        elf = tmp / "ch583_vendor_pwm.elf"
        run([cc, *target, "-nostartfiles", "--specs=nano.specs", "--specs=nosys.specs",
             "-T", root / LINKER, "-Wl,--gc-sections,--print-memory-usage",
             f'-Wl,-Map={tmp / "ch583_vendor_pwm.map"}', *objects,
             root / LIBRARY, "-lm", "-o", elf])
        verify_elf(elf, 2)
        run([size, elf])
    print("PASS: unchanged CH583 PWM example compiled and linked. "
          "CH582 part, pins and runtime remain unverified. No binary exported or flashed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    parser.add_argument("--cc", required=True, help="WCH-capable GCC executable")
    parser.add_argument("--size", required=True, help="Matching binutils size executable")
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.size)


if __name__ == "__main__":
    main()
