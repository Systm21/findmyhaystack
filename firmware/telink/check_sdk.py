#!/usr/bin/env python3
"""Verify the pinned Telink B85 GPIO demo build inputs; no code execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from check_gpio_example import C_OPTIONS

REVISION = "560fb334878028136150abfa3738a5af682349a7"
CONFIG = "cmake_configs/B85_Driver_Demo_cmake.json"
INPUTS = {
    CONFIG: "5fc78f861020047ce7bfecbe94cff68a98a286fc",
    "demo/vendor/GPIO_Demo/main.c": "ec1989900b211d2a1377575529237b1d1cc24fd1",
    "demo/vendor/GPIO_Demo/app.c": "96e0fbfb25e45723837bcbe27ba1ff17e75adb1b",
    "project/tlsr_tc32/B85/boot.link": "87b95f740ae5a05f4c66227b08b9dfee5412896d",
    "chip/B85/drivers/lib/libdriver.a": "3a05bf2e8b26dd68f7bc36df8e9ed53f2f428a38",
}
REQUIRED_FLAGS = {
    "-DMCU_CORE_B85=1", "-std=gnu99", "-fpack-struct", "-fshort-enums",
    "-fshort-wchar", "-fms-extensions", "-ffunction-sections", "-fdata-sections",
}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)


def blob_id(path):
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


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
        if not path.is_file() or path.is_symlink() or blob_id(path) != expected:
            raise ValueError(f"Unexpected pinned input {rel}")
    config = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    targets = [t for t in config["targets"] if t["name"] == "GPIO_Demo"]
    if len(targets) != 1:
        raise ValueError("Expected exactly one GPIO_Demo target")
    target = targets[0]
    if (target["toolchain"] != "TC32-GCC Toolchain" or target["compiler"] != "gcc"
            or tuple(target["c_compile_options"]) != C_OPTIONS
            or "-DMCU_STARTUP_FLASH" not in target["asm_compile_options"]
            or target["linker_libraries"] != ["driver"]
            or "-T${CMAKE_CURRENT_SOURCE_DIR}/project/tlsr_tc32/B85/boot.link"
               not in target["linker_options"]):
        raise ValueError("Unexpected target compiler, ABI or linker configuration")
    for rel in target["directories"]:
        path = root / rel
        if not path.is_dir() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Missing/invalid source directory {rel}")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    args = parser.parse_args()
    target = verify(args.sdk_root)
    print(f"PASS pinned B85 {target['name']} metadata, source and library inputs.")
    print("No target code compiled or executed by this check.")


if __name__ == "__main__":
    main()
