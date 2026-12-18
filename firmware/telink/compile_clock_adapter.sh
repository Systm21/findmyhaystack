#!/bin/bash
# Compile-only clock adapter and common one-shot timer against pinned SDK.
set -euo pipefail
cc=/opt/toolchain/tc32/bin/tc32-elf-gcc
objdump=/opt/toolchain/tc32/bin/tc32-elf-objdump
test "$("$cc" -dumpversion)" = 4.5.1.tc32-elf-1.5
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
flags=(-O2 -fpack-struct -fshort-enums -finline-small-functions
       -I/sdk/chip/B85/drivers -I/sdk/demo/vendor/common/B85/calibration
       -I/sdk/demo/vendor/common/common -I/sdk/demo/vendor/common/B85/flash_internal_private_func
       -I/sdk/common -DMCU_CORE_B85=1 -std=gnu99 -fshort-wchar -fms-extensions
       -ffunction-sections -fdata-sections)
for src in /checks/b85_clock.c /checks/b85_clock_math.c /platform/tick_deadline.c /platform/power_lease.c /platform/adc_session.c; do
  obj="$(basename "$src" .c).o"
  "$cc" "${flags[@]}" -c "$src" -o "$obj"
  info=$("$objdump" -f "$obj")
  printf '%s\n' "$info"
  grep -q 'file format elf32-littletc32' <<< "$info"
  grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
done
echo 'PASS Telink clock adapter and portable platform service TC32 objects'
