"""Verify specific SDK headers and syntax-check a neutral API contract.

No SDK download, copied SDK, link, binary, flashing, or hardware code.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

PIN = "019b881e43da6730ea24977fd6c8a20532f36763"
HEADERS = {
    "components/inc/types.h": "4836eb5b780462a412bb71d0a15d445c275cf2eb",
    "components/osal/include/OSAL_Timers.h": "1b20b130201730b0b80e20db30e25350809f190f",
    "components/osal/include/OSAL_PwrMgr.h": "18d08f17261b862230f62eaf336b3a5c950f505b",
    "components/osal/include/comdef.h": "c5c0c372d57df3a9c32759a7317607d3c40b11d5",
}


def git_blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def verify_headers(root, expected=HEADERS):
    root = root.resolve()
    for name, blob_id in expected.items():
        path = root / name
        if not path.resolve().is_relative_to(root):
            raise ValueError(f"{name}: header escapes SDK root")
        if not path.is_file():
            raise ValueError(f"{name}: missing SDK header")
        actual = git_blob_id(path.read_bytes())
        if actual != blob_id:
            raise ValueError(f"{name}: hash mismatch (expected {blob_id}, found {actual})")


def compile_command(root, cc, host_32=False):
    probe = Path(__file__).with_name("sdk_headers_probe.c").resolve()
    target = ["-m32"] if host_32 else ["-mcpu=cortex-m0", "-mthumb"]
    return [
        cc, *target, "-ffreestanding", "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-fsyntax-only", "-isystem", str(root / "components/inc"),
        "-isystem", str(root / "components/osal/include"), str(probe),
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk_root", type=Path)
    parser.add_argument("--cc", help="Path to compiler executable")
    parser.add_argument("--host-32", action="store_true", help="Explicit host-only ILP32 syntax test")
    args = parser.parse_args(argv)
    cc = args.cc or ("gcc" if args.host_32 else "arm-none-eabi-gcc")
    root = args.sdk_root.resolve()
    try:
        verify_headers(root)
        subprocess.run(compile_command(root, cc, args.host_32), check=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"SDK header probe failed: {error}", file=sys.stderr)
        return 1
    scope = "host ILP32" if args.host_32 else "Cortex-M0 compiler options"
    print(f"SDK header probe passed ({scope}); four blob hashes match {PIN}.")
    print("Declaration-only result; no link, firmware build, or exact B silicon validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
