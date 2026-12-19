#!/bin/bash
# Stock vendor PM_Demo or explicit one-shot non-radio measurement link diagnostic.
# Invoke only in the isolated pinned manufacturer container, after the
# host verifier; consume its tracked source inventory on standard input.
set -euo pipefail
export LC_ALL=C
mode=${1:-stock}
case "$mode" in
  stock|measure0|measure1) ;;
  *) echo "Unexpected PM build profile" >&2; exit 2 ;;
esac
test "$#" -le 1

cc=$(command -v tc32-elf-gcc || true)
if [ -z "$cc" ]; then
  mapfile -t compilers < <(find /opt -name tc32-elf-gcc -print)
  test "${#compilers[@]}" -eq 1
  cc="${compilers[0]}"
fi
test -x "$cc"
printf 'Compiler resolved: %s\n' "$cc"
"$cc" --version
version=$("$cc" -dumpversion)
printf 'Compiler dumpversion: %s\n' "$version"
test "$version" = "4.5.1.tc32-elf-1.5"

tool() {
  local name="$1" path
  path="$(dirname "$cc")/tc32-elf-$name"
  if [ ! -x "$path" ]; then
    path=$(command -v "tc32-elf-$name" || true)
  fi
  if [ -z "$path" ] || [ ! -x "$path" ]; then
    local candidates=()
    mapfile -t candidates < <(find /opt -name "tc32-elf-$name" -print)
    test "${#candidates[@]}" -eq 1
    path="${candidates[0]}"
  fi
  test -x "$path"
  printf '%s\n' "$path"
}
ld=$(tool ld)
objdump=$(tool objdump)
nm=$(tool nm)
size=$(tool size)

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
# Fixed PM_Demo options from pinned vendor project JSON. CMake's legacy
# include_sources path recursively collects c/S/cpp, deduplicates and sorts.
dirs=(
  chip/B85/boot
  chip/B85/drivers
  common
  demo/vendor/PM_Demo
  demo/vendor/common/B85/calibration
  demo/vendor/common/B85/flash_internal_private_func
  demo/vendor/common/common
)
# The host inventory is based on Git-tracked files, not paths found
# opportunistically by the compiler/container.
cat > expected_paths.txt
test -s expected_paths.txt
sdk_dirs=()
for dir in "${dirs[@]}"; do
  test -d "/sdk/$dir"
  sdk_dirs+=("/sdk/$dir")
done
find "${sdk_dirs[@]}" -type f \( -name '*.c' -o -name '*.S' -o -name '*.cpp' \) \
  -print | sed 's@^/sdk/@@' | sort -u > source_paths.txt
diff -u expected_paths.txt source_paths.txt
mapfile -t sources < source_paths.txt
printf 'Verified exact tracked PM source list: %s units.\n' "${#sources[@]}"
for required in chip/B85/boot/cstartup_flash.S demo/vendor/PM_Demo/main.c demo/vendor/PM_Demo/app.c; do
  grep -Fxq "$required" source_paths.txt
done

cflags=(-O2 -fpack-struct -fshort-enums -finline-small-functions
  -I/sdk/chip/B85/drivers -I/sdk/demo/vendor/common/B85/calibration
  -I/sdk/demo/vendor/common/common -I/sdk/demo/vendor/common/B85/flash_internal_private_func
  -I/sdk/common -DMCU_CORE_B85=1 -std=gnu99 -fshort-wchar -fms-extensions
  -ffunction-sections -fdata-sections)
asmflags=(-DMCU_STARTUP_FLASH)
objects=()
for src in "${sources[@]}"; do
  # Preserve source paths to avoid collisions between unrelated basenames.
  obj="obj/$src.o"
  mkdir -p "$(dirname "$obj")"
  printf 'Compile %s\n' "$src"
  if [[ "$mode" != stock && "$src" == demo/vendor/PM_Demo/app.c ]]; then
    "$cc" "${cflags[@]}" -I/sdk/demo/vendor/PM_Demo \
      "-DFMH_B85_MEASURE=${mode#measure}" -Werror=implicit-function-declaration \
      -c /checks/b85_suspend_measure.c -o "$obj"
  else
    case "$src" in
    *.c) "$cc" "${cflags[@]}" -c "/sdk/$src" -o "$obj" ;;
    *.S) "$cc" "${asmflags[@]}" -c "/sdk/$src" -o "$obj" ;;
    *) echo "Unexpected source suffix: $src" >&2; exit 1 ;;
    esac
  fi
  test "$(od -An -tx1 -N6 "$obj" | tr -d '[:space:]')" = 7f454c460101
  test "$(od -An -tx1 -j16 -N2 "$obj" | tr -d '[:space:]')" = 0100
  info=$("$objdump" -f "$obj")
  grep -q 'file format elf32-littletc32' <<< "$info"
  grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
  objects+=("$obj")
done

# The prior compile-only gate checks these same real PM symbol references.
"$nm" -u obj/demo/vendor/PM_Demo/main.c.o | awk '$1 == "U" {print $2}' > main.undefined
"$nm" -u obj/demo/vendor/PM_Demo/app.c.o | awk '$1 == "U" {print $2}' > app.undefined
for symbol in cpu_sleep_wakeup cpu_sleep_wakeup_32k_rc pm_tim_recover_32k_rc; do
  grep -Fxq "$symbol" main.undefined
done
if [[ "$mode" == measure0 ]]; then
  if grep -Fxq cpu_sleep_wakeup app.undefined; then
    echo "Unexpected sleep call in active baseline" >&2
    exit 1
  fi
else
  grep -Fxq cpu_sleep_wakeup app.undefined
fi
if [[ "$mode" != stock ]]; then
  grep -Fxq rc_24m_cal app.undefined
  if grep -Ei '^(rf_|ble_|blc_ll_|bls_ll_)' app.undefined; then
    echo "Unexpected RF application references" >&2
    exit 1
  fi
fi

# Match vendor TC32 direct-link template and PM target link script/library.
# -Map is the sole extra diagnostic option. Deliberately skip vendor
# post-build checks, objcopy, flash and every SDK executable target.
test -f /sdk/project/tlsr_tc32/B85/boot.link
test -f /sdk/chip/B85/drivers/lib/libdriver.a
"$ld" --gc-sections -T/sdk/project/tlsr_tc32/B85/boot.link \
  -Map=PM_Demo.map "${objects[@]}" -o PM_Demo.elf \
  -L/sdk/chip/B85/drivers/lib -ldriver

# ELF32 little-endian executable, vendor TC32 architecture.
test "$(od -An -tx1 -N6 PM_Demo.elf | tr -d '[:space:]')" = 7f454c460101
test "$(od -An -tx1 -j16 -N2 PM_Demo.elf | tr -d '[:space:]')" = 0200
test "$(od -An -tx1 -j24 -N4 PM_Demo.elf | tr -d '[:space:]')" = 00000000
info=$("$objdump" -f PM_Demo.elf)
printf '%s\n' "$info"
grep -q 'file format elf32-littletc32' <<< "$info"
grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
grep -Eq 'start address 0x0+$' <<< "$info"
sections=$("$objdump" -h PM_Demo.elf)
printf '%s\n' "$sections"
for section in vectors ram_code text bss; do
  grep -Eq "^[[:space:]]*[0-9]+[[:space:]]+\.${section}[[:space:]]" <<< "$sections"
done
"$nm" -u PM_Demo.elf > undefined.txt
if [ -s undefined.txt ]; then
  cat undefined.txt >&2
  echo 'Unexpected unresolved symbols in PM lab ELF' >&2
  exit 1
fi
"$nm" -n PM_Demo.elf > symbols.txt
awk '$3 == "__start" && $1 ~ /^0+$/ { found=1 } END { exit !found }' symbols.txt
# Verify that the real sleep and RC recovery symbols survived section GC
# and are defined in the linked image. This is linkage evidence, not proof
# that the PM routines run or that sleep/wake occurs.
for symbol in cpu_sleep_wakeup cpu_sleep_wakeup_32k_rc pm_tim_recover_32k_rc; do
  awk -v sym="$symbol" '$3 == sym && $2 !~ /^[Uu]$/ { n++ } END { exit n != 1 }' symbols.txt
  printf 'PASS linked PM symbol: %s\n' "$symbol"
done
if [[ "$mode" != stock ]]; then
  for symbol in fmh_b85_measure_status fmh_b85_measure_wake_result fmh_b85_measure_wake_source; do
    awk -v sym="$symbol" '$3 == sym && $2 ~ /^[BbDd]$/ { n++ } END { exit n != 1 }' symbols.txt
  done
fi
"$size" -t PM_Demo.elf
# Parent validation consumes these standardized boundaries. No binary
# contents are exported: only named vendor linker symbols and map lines.
names='__start|__LOAD_FLASH|__LOAD_RAM|__LOAD_DUT|__SRAM_SIZE|_ramcode_size_align_256_|_rstored_|_retention_data_start_|_retention_data_end_|_start_data_|_end_data_|_start_bss_|_end_bss_|_bin_size_|_retention_use_size_div_16_'
echo FMH_B85_SYMBOLS_BEGIN
awk -v names="$names" '$3 ~ ("^(" names ")$")' symbols.txt
echo FMH_B85_SYMBOLS_END
echo FMH_B85_MAP_BEGIN
grep -E "[[:space:]]($names)([[:space:]=,)]|$)|PROVIDE[[:space:]]*\([[:space:]]*($names)([[:space:]=]|$)" PM_Demo.map || true
echo FMH_B85_MAP_END
echo "PASS PM profile=$mode: non-radio link diagnostic; ELF and map temporary, no image or device operation."
