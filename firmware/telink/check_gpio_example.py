#!/usr/bin/env python3
"""Compile two unchanged Telink B85 GPIO demo C translation units.

Uses the external, pinned tc_platform_sdk and caller-provided trusted
TC32 GCC 4.3 toolchain. This is intentionally a compile-only test: no SDK
binaries are linked, no post-build hooks executed, and no image produced.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

REVISION = "560fb334878028136150abfa3738a5af682349a7"
CONFIG = Path("cmake_configs/B85_Driver_Demo_cmake.json")
CONFIG_BLOB = "5fc78f861020047ce7bfecbe94cff68a98a286fc"
APP = Path("demo/vendor/GPIO_Demo")
SOURCES = (APP / "main.c", APP / "app.c")
INCLUDES = (
    "chip/B85/drivers",
    "demo/vendor/common/B85/calibration",
    "demo/vendor/common/common",
    "demo/vendor/common/B85/flash_internal_private_func",
    "common",
)
# These are the C options supplied by the pinned vendor CMake GPIO target.
C_OPTIONS = (
    "-O2",
    "-fpack-struct",
    "-fshort-enums",
    "-finline-small-functions",
    *(f"-I${{CMAKE_CURRENT_SOURCE_DIR}}/{path}" for path in INCLUDES),
    "-DMCU_CORE_B85=1",
    "-std=gnu99",
    "-fshort-wchar",
    "-fms-extensions",
    "-ffunction-sections",
    "-fdata-sections",
)


def git(root, *args):
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={root}", "-C", str(root), *args],
        text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    )


def validate_sdk(root):
    root = root.resolve(strict=True)
    if git(root, "rev-parse", "HEAD").strip() != REVISION:
        raise ValueError(f"Expected clean Telink SDK checkout at {REVISION}")
    paths = (CONFIG, APP, *(Path(path) for path in INCLUDES))
    path_args = [str(path) for path in paths]
    status = git(root, "status", "--porcelain", "--untracked-files=all",
                 "--ignored=matching", "--", *path_args)
    if status.strip():
        raise ValueError("SDK compile inputs contain changed/untracked/ignored files")
    # git status can skip assume-unchanged or skip-worktree files.
    entries = git(root, "ls-files", "-v", "--", *path_args).splitlines()
    if any(entry and entry[0] != "H" for entry in entries):
        raise ValueError("SDK compile inputs include nonordinary tracked entries")
    raw = (root / CONFIG).read_bytes()
    blob_id = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    if blob_id != CONFIG_BLOB:
        raise ValueError("Unexpected vendor GPIO target configuration blob")
    config = json.loads(raw)
    targets = [target for target in config["targets"] if target["name"] == "GPIO_Demo"]
    if len(targets) != 1:
        raise ValueError("Expected exactly one GPIO_Demo target")
    target = targets[0]
    if (target["toolchain"] != "TC32-GCC Toolchain"
            or target["global_options"] or tuple(target["c_compile_options"]) != C_OPTIONS):
        raise ValueError("Unexpected vendor GPIO target toolchain or compile flags")
    for path in (*SOURCES, APP / "app_config.h"):
        if not (root / path).is_file():
            raise FileNotFoundError(root / path)
        git(root, "ls-files", "--error-unmatch", str(path))
    for path in INCLUDES:
        if not (root / path).is_dir():
            raise NotADirectoryError(root / path)
    return root


def run(cmd, *, cwd):
    subprocess.run([str(x) for x in cmd], cwd=cwd, check=True)


def check_object(path, objdump, cwd):
    with path.open("rb") as stream:
        header = stream.read(52)
    # ELF32, little-endian, relocatable; explicitly reject linked outputs.
    if (len(header) != 52 or header[:6] != b"\x7fELF\x01\x01"
            or struct.unpack_from("<H", header, 16)[0] != 1):
        raise ValueError(f"Expected a relocatable ELF32 little-endian object: {path.name}")
    info = subprocess.check_output([str(objdump), "-f", str(path)], cwd=cwd, text=True)
    if ("file format elf32-littletc32" not in info
            or not re.search(r"architecture:\s*tc32(?:\s|,|$)", info)):
        raise ValueError(f"Object is not the documented TC32 architecture: {path.name}")
    print(info.strip(), flush=True)


def compile_gpio(sdk_root, cc, objdump):
    root = validate_sdk(sdk_root)
    cc = cc.absolute()
    objdump = objdump.absolute()
    if not cc.is_file() or not objdump.is_file():
        raise FileNotFoundError("Explicit TC32 GCC and objdump paths must exist")
    flags = [opt.replace("${CMAKE_CURRENT_SOURCE_DIR}", str(root)) for opt in C_OPTIONS]
    with tempfile.TemporaryDirectory(prefix="fmh-telink-gpio-") as workdir:
        tmp = Path(workdir)
        version = subprocess.check_output([str(cc), "-dumpversion"], cwd=tmp, text=True).strip()
        if not re.fullmatch(r"4\.3(?:\.\d+)?", version):
            raise ValueError(f"Expected vendor TC32 GCC 4.3 series; found {version!r}")
        run([cc, "--version"], cwd=tmp)
        for source in SOURCES:
            output = tmp / f"{source.stem}.o"
            run([cc, *flags, "-c", root / source, "-o", output], cwd=tmp)
            check_object(output, objdump, tmp)
    print("PASS: unchanged GPIO demo main.c and app.c compiled as TC32 relocatable objects; "
          "not linked, no firmware image, no hardware/RF validation.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    parser.add_argument("--cc", type=Path, required=True, help="Path to trusted tc32-elf-gcc")
    parser.add_argument("--objdump", type=Path, help="Path to matching tc32-elf-objdump (default sibling)")
    args = parser.parse_args()
    compile_gpio(args.sdk_root, args.cc, args.objdump or args.cc.with_name("tc32-elf-objdump"))


if __name__ == "__main__":
    main()
