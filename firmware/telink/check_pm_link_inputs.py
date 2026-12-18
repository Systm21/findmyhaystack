#!/usr/bin/env python3
"""Verify pinned stock B85 PM link inputs; emit tracked source inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from check_pm_sdk import APP, CONFIG, DIRECTORIES, git, verify

STARTUP = "chip/B85/boot/cstartup_flash.S"
LINKER = "project/tlsr_tc32/B85/boot.link"
LIBRARY = "chip/B85/drivers/lib/libdriver.a"
LINK_INPUTS = {
    STARTUP: "d9ef82a29ac925867528ca6a76f13c71026dfcf7",
    LINKER: "87b95f740ae5a05f4c66227b08b9dfee5412896d",
    LIBRARY: "3a05bf2e8b26dd68f7bc36df8e9ed53f2f428a38",
}


def validate_link_target(target):
    if (target["linker_script"] or target["linker_options"] != [
            "--gc-sections", "-T${CMAKE_CURRENT_SOURCE_DIR}/project/tlsr_tc32/B85/boot.link"
        ] or target["linker_directories"] != [
            "${CMAKE_CURRENT_SOURCE_DIR}/chip/B85/drivers/lib"
        ] or target["linker_libraries"] != ["driver"]
            or target["sub_directories"] or target["cpp_compile_options"]):
        raise ValueError("Unexpected PM_Demo link recipe")


def inventory(root):
    root = root.resolve(strict=True)
    verify(root)
    config = json.loads((root / CONFIG).read_bytes())
    target = next(t for t in config["targets"] if t["name"] == "PM_Demo")
    validate_link_target(target)
    for rel, expected in LINK_INPUTS.items():
        path = root / rel
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Invalid PM link input {rel}")
        data = path.read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()
        if blob != expected:
            raise ValueError(f"Unexpected PM link input blob {rel}")
    # CMake recursively collects/deduplicates .c/.S/.cpp under the target
    # directories. Derive the inventory from the clean pinned Git tree,
    # then compare it with the mounted filesystem inside the compiler.
    sources = set()
    for rel in git(root, "ls-files", "-z", "--", *DIRECTORIES).split("\0"):
        if Path(rel).suffix not in (".c", ".S", ".cpp"):
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+", rel) or ".." in Path(rel).parts:
            raise ValueError(f"Unexpected SDK source path {rel!r}")
        if Path(rel).suffix == ".cpp":
            raise ValueError(f"Unexpected C++ unit in stock C/assembly project: {rel}")
        path = root / rel
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Invalid SDK source path {rel!r}")
        sources.add(rel)
    required = {STARTUP, f"{APP}/main.c", f"{APP}/app.c"}
    if not required <= sources:
        raise ValueError("Incomplete PM_Demo C/assembly source inventory")
    return sorted(sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    args = parser.parse_args()
    # Stdout is consumed as a file manifest, not shell code.
    for source in inventory(args.sdk_root):
        print(source)


if __name__ == "__main__":
    main()
