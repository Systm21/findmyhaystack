#!/bin/bash
# Called only after host-side pinned SDK verification, with read-only mounts.
set -euo pipefail
cc=$(command -v tc32-elf-gcc || true)
if [ -z "$cc" ]; then
  mapfile -t compilers < <(find /opt -name tc32-elf-gcc -print)
  test "${#compilers[@]}" -eq 1
  cc="${compilers[0]}"
fi
test -x "$cc"
cc=$(readlink -f "$cc")
objdump="$(dirname "$cc")/tc32-elf-objdump"
test -x "$objdump"
version=$("$cc" -dumpversion)
[[ "$version" =~ ^4\.3(\.[0-9]+)?$ ]]
"$cc" --version

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
# Fixed C options from the pinned manufacturer's GPIO_Demo JSON target.
flags=(-O2 -fpack-struct -fshort-enums -finline-small-functions
  -I/sdk/chip/B85/drivers -I/sdk/demo/vendor/common/B85/calibration
  -I/sdk/demo/vendor/common/common -I/sdk/demo/vendor/common/B85/flash_internal_private_func
  -I/sdk/common -DMCU_CORE_B85=1 -std=gnu99 -fshort-wchar -fms-extensions
  -ffunction-sections -fdata-sections)
for src in main app; do
  "$cc" "${flags[@]}" -c "/sdk/demo/vendor/GPIO_Demo/$src.c" -o "$src.o"
  test "$(od -An -tx1 -N6 "$src.o" | tr -d '[:space:]')" = 7f454c460101
  test "$(od -An -tx1 -j16 -N2 "$src.o" | tr -d '[:space:]')" = 0100
  info=$("$objdump" -f "$src.o")
  printf '%s\n' "$info"
  grep -q 'file format elf32-littletc32' <<< "$info"
  grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
done
echo 'PASS: unchanged GPIO demo compiled as TC32 relocatable objects; no image produced.'
