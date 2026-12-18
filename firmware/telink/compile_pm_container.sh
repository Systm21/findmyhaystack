#!/bin/bash
# Compile-only diagnostic for stock vendor PM_Demo in pinned TC32 container.
# Run only after host check_pm_sdk.py, with /sdk read-only and no networking.
set -euo pipefail
export LC_ALL=C
cc=$(command -v tc32-elf-gcc || true)
if [ -z "$cc" ]; then
  mapfile -t compilers < <(find /opt -name tc32-elf-gcc -print)
  test "${#compilers[@]}" -eq 1
  cc="${compilers[0]}"
fi
test -x "$cc"
version=$("$cc" -dumpversion)
printf 'Compiler dumpversion: %s\n' "$version"
test "$version" = "4.5.1.tc32-elf-1.5"
tool() {
  local name="$1" path
  path="$(dirname "$cc")/tc32-elf-$name"
  if [ ! -x "$path" ]; then path=$(command -v "tc32-elf-$name" || true); fi
  if [ -z "$path" ] || [ ! -x "$path" ]; then
    local candidates=()
    mapfile -t candidates < <(find /opt -name "tc32-elf-$name" -print)
    test "${#candidates[@]}" -eq 1
    path="${candidates[0]}"
  fi
  test -x "$path"
  printf '%s\n' "$path"
}
objdump=$(tool objdump)
nm=$(tool nm)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
cflags=(-O2 -fpack-struct -fshort-enums -finline-small-functions
  -I/sdk/chip/B85/drivers -I/sdk/demo/vendor/common/B85/calibration
  -I/sdk/demo/vendor/common/common -I/sdk/demo/vendor/common/B85/flash_internal_private_func
  -I/sdk/common -DMCU_CORE_B85=1 -std=gnu99 -fshort-wchar -fms-extensions
  -ffunction-sections -fdata-sections)
for unit in main app; do
  "$cc" "${cflags[@]}" -c "/sdk/demo/vendor/PM_Demo/$unit.c" -o "$unit.o"
  test "$(od -An -tx1 -N6 "$unit.o" | tr -d '[:space:]')" = 7f454c460101
  test "$(od -An -tx1 -j16 -N2 "$unit.o" | tr -d '[:space:]')" = 0100
  info=$("$objdump" -f "$unit.o")
  grep -q 'file format elf32-littletc32' <<< "$info"
  grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
  "$nm" -u "$unit.o" | awk '$1 == "U" {print $2}' > "$unit.undefined"
  printf 'PASS %s.c: relocatable TC32 ELF\n' "$unit"
done
# B85 main selects the RC-specific SDK PM handler; application uses the
# SDK's function-pointer API to request a timer-based suspend/wake.
for symbol in cpu_sleep_wakeup cpu_sleep_wakeup_32k_rc pm_tim_recover_32k_rc; do
  grep -Fxq "$symbol" main.undefined
  printf 'PASS main.c refers to %s\n' "$symbol"
done
grep -Fxq cpu_sleep_wakeup app.undefined
printf 'PASS app.c refers to cpu_sleep_wakeup\n'
# Do not link, run, flash, invoke vendor hooks, or export objects.
echo 'PASS unchanged vendor PM_Demo compile-only; no image/device operation.'
