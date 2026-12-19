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
