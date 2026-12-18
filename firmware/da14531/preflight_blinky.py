#!/usr/bin/env python3
"""Read-only local SDK6 Blinky inventory/preflight; never runs a build or SDK code."""
import argparse
import hashlib
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

BLINKY_PROJECT = Path(
    "projects/target_apps/peripheral_examples/blinky/Keil_5/blinky.uvprojx"
)
MAX_XML_SIZE = 8 * 1024 * 1024


def read_project(root):
    root = root.resolve(strict=True)
    file = (root / BLINKY_PROJECT).resolve(strict=True)
    if not file.is_relative_to(root) or not file.is_file():
        raise ValueError("Expected Blinky project inside authorized SDK root")
    with file.open("rb") as stream:
        data = stream.read(MAX_XML_SIZE + 1)
    if not data or len(data) > MAX_XML_SIZE:
        raise ValueError("Invalid Blinky project file size")
    # Reject DTDs/entities, including potentially portable UTF-16 encodings.
    # Keil XML is small UTF-8/ASCII; do not interpret a different encoding.
    project = data.decode("utf-8-sig")
    if "\x00" in project or re.search(r"<!\s*(DOCTYPE|ENTITY)\b", project, re.I):
        raise ValueError("Unsupported XML declaration or encoding")
    parsed = ET.fromstring(project)
    if parsed.tag != "Project":
        raise ValueError("Not a recognized Keil Project XML document")
    targets = {}
    for entry in parsed.findall("./Targets/Target"):
        name = (entry.findtext("TargetName") or "").strip()
        device = (entry.findtext("TargetOption/TargetCommonOption/Device") or "").strip()
        toolset = (entry.findtext("ToolsetName") or "").strip()
        if not name or not device or not toolset or name in targets:
            raise ValueError("Missing or duplicate Keil target metadata")
        targets[name] = (device, toolset)
    if not targets:
        raise ValueError("No Keil targets found")
    return hashlib.sha256(data).hexdigest(), targets


def check_selection(digest, targets, expected_sha, target, device, toolset):
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha):
        raise ValueError("Expected SHA-256 must contain exactly 64 hexadecimal digits")
    if digest != expected_sha.lower():
        raise ValueError("Blinky project SHA-256 differs from supplied value")
    # Only a DA14531-labelled Device entry can be selected. Keil metadata
    # may not distinguish -00/-01: this is not proof of actual board variant.
    if not re.fullmatch(r"DA14531(?:-00|-01)?", device, flags=re.I):
        raise ValueError("Expected DA14531 device metadata (not another SmartBond SoC)")
    if targets.get(target) != (device, toolset):
        raise ValueError("Requested target, device and toolset do not match project metadata")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("inventory", help="List local Blinky project hash and exact target metadata")
    preflight = sub.add_parser("preflight", help="Check locally selected target and project hash")
    preflight.add_argument("--expected-project-sha256", required=True)
    preflight.add_argument("--target", required=True)
    preflight.add_argument("--device", required=True)
    preflight.add_argument("--toolset", required=True)
    preflight.add_argument("--authorized-sdk", action="store_true", required=True,
                           help="Attest SDK was lawfully obtained and access/build terms reviewed")
    args = parser.parse_args(argv)
    try:
        digest, targets = read_project(args.sdk_root)
        if args.action == "inventory":
            print(f"Project SHA-256: {digest}")
            for name, (device, toolset) in sorted(targets.items()):
                print(f"target={name!r} device={device!r} toolset={toolset!r}")
            print("Inventory only; no build or license verification.")
        else:
            check_selection(digest, targets, args.expected_project_sha256,
                            args.target, args.device, args.toolset)
            print("PASS Blinky project selection metadata only. "
                  "SDK integrity, license, compiler, board and build remain independently unverified.")
    except (OSError, ValueError, UnicodeError, ET.ParseError) as err:
        print(f"FAIL: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
