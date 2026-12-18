#!/usr/bin/env python3
"""Verify clean pinned Telink B85 PM_Demo source before isolated compilation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

REVISION = "560fb334878028136150abfa3738a5af682349a7"
CONFIG = "cmake_configs/B85_Driver_Demo_cmake.json"
APP = "demo/vendor/PM_Demo"
INPUTS = {
    CONFIG: "5fc78f861020047ce7bfecbe94cff68a98a286fc",
    f"{APP}/main.c": "893665fc79130d2f0cf183478248f85a018ba8b2",
    f"{APP}/app.c": "f9b6215e94afd4b1f660546e54874090f132527f",
    f"{APP}/app_config.h": "3bfc7848bb72774bf42b138c18ba71c11be233a3",
    "chip/B85/drivers/lib/include/pm.h": "57c89ab6eb0166046089d93c318c6d38b964face",
}
INCLUDES = (
    "chip/B85/drivers", "demo/vendor/common/B85/calibration",
    "demo/vendor/common/common", "demo/vendor/common/B85/flash_internal_private_func",
    "common",
)
C_OPTIONS = (
    "-O2", "-fpack-struct", "-fshort-enums", "-finline-small-functions",
    *(f"-I${{CMAKE_CURRENT_SOURCE_DIR}}/{path}" for path in INCLUDES),
    "-DMCU_CORE_B85=1", "-std=gnu99", "-fshort-wchar", "-fms-extensions",
    "-ffunction-sections", "-fdata-sections",
)
DIRECTORIES = (
    "chip/B85/boot", "chip/B85/drivers", "common", APP,
    *INCLUDES[1:2], INCLUDES[3], INCLUDES[2],
)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)


def validate_target(config):
    matches = [t for t in config["targets"] if t["name"] == "PM_Demo"]
    if len(matches) != 1:
        raise ValueError("Expected exactly one PM_Demo target")
    target = matches[0]
    if (target["toolchain"] != "TC32-GCC Toolchain" or target["compiler"] != "gcc"
            or target["global_options"] or tuple(target["c_compile_options"]) != C_OPTIONS
            or tuple(target["directories"]) != DIRECTORIES
            or target["asm_compile_options"] != ["-DMCU_STARTUP_FLASH"]):
        raise ValueError("Unexpected PM_Demo target source list or compiler/ABI settings")


def validate_mode(source):
    modes = re.findall(r"^\s*#\s*define\s+PM_MODE\s+(\w+)\b", source, re.MULTILINE)
    if modes != ["SUSPEND_32K_RC_WAKEUP"]:
        raise ValueError("Expected stock B85 timer-only RC suspend selection")


def verify(root):
    root = root.resolve(strict=True)
    if git(root, "rev-parse", "HEAD").strip() != REVISION:
        raise ValueError("Unexpected SDK revision")
    if git(root, "status", "--porcelain", "--untracked-files=all", "--ignored=matching").strip():
        raise ValueError("External SDK checkout must be clean")
    if any(line and line[0] != "H" for line in git(root, "ls-files", "-v").splitlines()):
        raise ValueError("Nonordinary external SDK index entries")
    for rel, expected in INPUTS.items():
        path = root / rel
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Invalid pinned SDK input {rel}")
        data = path.read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()
        if blob != expected:
            raise ValueError(f"Unexpected pinned SDK blob {rel}")
    validate_target(json.loads((root / CONFIG).read_bytes()))
    validate_mode((root / APP / "app_config.h").read_text(encoding="utf-8"))
    for rel in DIRECTORIES:
        path = root / rel
        if not path.is_dir() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Invalid source directory {rel}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", required=True, type=Path)
    args = parser.parse_args()
    verify(args.sdk_root)
    print("PASS pinned B85 PM_Demo metadata and stock 32 kHz RC suspend timer mode.")


if __name__ == "__main__":
    main()
