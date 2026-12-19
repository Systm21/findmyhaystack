"""Local-only package writer for the isolated, non-radio SDK bench fixture.

The caller must validate both ELF files before calling this module. This
module never compiles, invokes a programmer, or uploads anything.
"""
import hashlib
import json
from pathlib import Path
import shutil

FILES = ("active.elf", "active.map", "sleep.elf", "sleep.map")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_destination(destination, forbidden_roots):
    # Never use an existing directory, including symlinks. Parent must exist.
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    parent = destination.parent.resolve(strict=True)
    target = parent / destination.name
    if not destination.name or any(
        target.is_relative_to(Path(root).resolve(strict=True))
        for root in forbidden_roots
    ):
        raise ValueError("Bundle output must be outside source and SDK checkouts")
    if not parent.is_dir():
        raise NotADirectoryError(parent)
    return target


def write_bundle(destination, forbidden_roots, inputs, metadata):
    """Create one new directory; manifest is written after all four files.

    Caller provides exact names and inspected files. This is intentionally
    not a general-purpose binary exporter or firmware distribution format.
    """
    if set(inputs) != set(FILES):
        raise ValueError("Expected both measurement ELF/map pairs")
    sources = {}
    for name in FILES:
        path = Path(inputs[name])
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Invalid measurement input: {name}")
        sources[name] = path
    target = validate_destination(destination, forbidden_roots)
    target.mkdir(mode=0o700, exist_ok=False)
    created = []
    try:
        records = {}
        for name, source in sources.items():
            dest = target / name
            # Exclusive file creation; do not overwrite existing content.
            with dest.open("xb") as stream:
                created.append(dest)
                with source.open("rb") as incoming:
                    shutil.copyfileobj(incoming, stream)
            records[name] = {"sha256": sha256(dest), "bytes": dest.stat().st_size}
        manifest = {
            "format": "fmh-neutral-measurement-v1",
            "purpose": "local non-radio laboratory measurement only",
            "target_execution_verified": False,
            "metadata": metadata,
            "files": records,
        }
        manifest_path = target / "manifest.json"
        with manifest_path.open("x", encoding="utf-8") as stream:
            created.append(manifest_path)
            json.dump(manifest, stream, indent=2, allow_nan=False)
            stream.write("\n")
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        target.rmdir()
        raise
    return target


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate manifest key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"Invalid manifest number: {value}")


def verify_bundle(directory, expected_profile):
    """Check a local bundle against its own manifest, not against hardware.

    This detects accidental damage and selection mistakes, not malicious
    changes to both the manifest and files. No binary is executed or loaded.
    """
    if expected_profile not in ("ch592-reference", "ch583-reference"):
        raise ValueError("An exact supported reference profile is required")
    directory = Path(directory)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Bundle must be a real directory")
    entries = {path.name: path for path in directory.iterdir()}
    if set(entries) != set(FILES) | {"manifest.json"}:
        raise ValueError("Bundle has missing or unexpected entries")
    if any(path.is_symlink() or not path.is_file() for path in entries.values()):
        raise ValueError("Bundle entries must be regular files, not links")
    with entries["manifest.json"].open("r", encoding="utf-8") as stream:
        manifest = json.load(stream, object_pairs_hook=_unique_pairs,
                             parse_constant=_invalid_constant)
    if not isinstance(manifest, dict) or set(manifest) != {
        "format", "purpose", "target_execution_verified", "metadata", "files",
    }:
        raise ValueError("Unexpected manifest structure")
    if (manifest["format"] != "fmh-neutral-measurement-v1" or
            manifest["purpose"] != "local non-radio laboratory measurement only" or
            manifest["target_execution_verified"] is not False):
        raise ValueError("Unexpected measurement manifest type or verification claim")
    metadata = manifest["metadata"]
    if not isinstance(metadata, dict) or metadata.get("profile") != expected_profile:
        raise ValueError("Bundle profile does not match expected reference profile")
    records = manifest["files"]
    if not isinstance(records, dict) or set(records) != set(FILES):
        raise ValueError("Unexpected manifest file records")
    for name in FILES:
        record = records[name]
        path = entries[name]
        if (not isinstance(record, dict) or set(record) != {"bytes", "sha256"} or
                type(record["bytes"]) is not int or record["bytes"] <= 0 or
                not isinstance(record["sha256"], str)):
            raise ValueError(f"Invalid file record: {name}")
        if path.stat().st_size != record["bytes"] or sha256(path) != record["sha256"]:
            raise ValueError(f"Bundle integrity mismatch: {name}")
    return manifest


def main(argv=None):
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Check local non-radio bench bundle integrity")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-profile", required=True,
                        choices=("ch592-reference", "ch583-reference"))
    args = parser.parse_args(argv)
    try:
        verify_bundle(args.directory, args.expected_profile)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(f"Invalid measurement bundle: {exc}", file=sys.stderr)
        return 2
    print("PASS: file digests and declared reference profile match; "
          "not a signature, hardware check or execution test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
