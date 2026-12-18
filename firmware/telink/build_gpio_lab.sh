#!/bin/bash
# Non-radio vendor GPIO build only. Invoke in the pinned manufacturer's
# container after host SDK verification, with /sdk and /checks read-only.
set -euo pipefail
export LC_ALL=C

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
# Fixed GPIO_Demo options from pinned vendor project JSON. CMake's legacy
# include_sources path recursively collects c/S/cpp, deduplicates and sorts.
dirs=(
  chip/B85/boot
  chip/B85/drivers
  common
  demo/vendor/GPIO_Demo
  demo/vendor/common/B85/calibration
  demo/vendor/common/B85/flash_internal_private_func
  demo/vendor/common/common
)
expected=(
  chip/B85/boot/cstartup_copy_ramcode.S
  chip/B85/boot/cstartup_flash.S
  chip/B85/boot/cstartup_sram.S
  chip/B85/drivers/adc.c
  chip/B85/drivers/aes.c
  chip/B85/drivers/analog.c
  chip/B85/drivers/audio.c
  chip/B85/drivers/bsp.c
  chip/B85/drivers/clock.c
  chip/B85/drivers/flash.c
  chip/B85/drivers/flash/flash_common.c
  chip/B85/drivers/flash/flash_mid0113325e.c
  chip/B85/drivers/flash/flash_mid0114325e.c
  chip/B85/drivers/flash/flash_mid011460c8.c
  chip/B85/drivers/flash/flash_mid1060c8.c
  chip/B85/drivers/flash/flash_mid13325e.c
  chip/B85/drivers/flash/flash_mid134051.c
  chip/B85/drivers/flash/flash_mid136085.c
  chip/B85/drivers/flash/flash_mid1360c8.c
  chip/B85/drivers/flash/flash_mid1360eb.c
  chip/B85/drivers/flash/flash_mid14325e.c
  chip/B85/drivers/flash/flash_mid1460c8.c
  chip/B85/drivers/gpio.c
  chip/B85/drivers/i2c.c
  chip/B85/drivers/lpc.c
  chip/B85/drivers/printf.c
  chip/B85/drivers/qdec.c
  chip/B85/drivers/s7816.c
  chip/B85/drivers/spi.c
  chip/B85/drivers/timer.c
  chip/B85/drivers/uart.c
  chip/B85/drivers/usbhw.c
  chip/B85/drivers/watchdog.c
  common/div_mod.S
  common/sdk_version.c
  common/string.c
  demo/vendor/GPIO_Demo/app.c
  demo/vendor/GPIO_Demo/main.c
  demo/vendor/common/B85/calibration/calibration.c
  demo/vendor/common/B85/flash_internal_private_func/zb_flash_ctrl.c
  demo/vendor/common/common/common.c
  demo/vendor/common/common/hal_driver/flash/hal_flash.c
)
sdk_dirs=()
for dir in "${dirs[@]}"; do
  test -d "/sdk/$dir"
  sdk_dirs+=("/sdk/$dir")
done
find "${sdk_dirs[@]}" -type f \( -name '*.c' -o -name '*.S' -o -name '*.cpp' \) \
  -print | sed 's@^/sdk/@@' | sort -u > source_paths.txt
printf '%s\n' "${expected[@]}" > expected_paths.txt
diff -u expected_paths.txt source_paths.txt
mapfile -t sources < source_paths.txt
printf 'Verified exact pinned GPIO source list: %s units.\n' "${#sources[@]}"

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
  case "$src" in
    *.c) "$cc" "${cflags[@]}" -c "/sdk/$src" -o "$obj" ;;
    *.S) "$cc" "${asmflags[@]}" -c "/sdk/$src" -o "$obj" ;;
    *) echo "Unexpected source suffix: $src" >&2; exit 1 ;;
  esac
  test "$(od -An -tx1 -N6 "$obj" | tr -d '[:space:]')" = 7f454c460101
  test "$(od -An -tx1 -j16 -N2 "$obj" | tr -d '[:space:]')" = 0100
  info=$("$objdump" -f "$obj")
  grep -q 'file format elf32-littletc32' <<< "$info"
  grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
  objects+=("$obj")
done

# Match vendor TC32 direct-link template and GPIO target link script/library.
# -Map is the sole extra diagnostic option. Deliberately skip vendor
# post-build checks, objcopy, flash and every SDK executable target.
test -f /sdk/project/tlsr_tc32/B85/boot.link
test -f /sdk/chip/B85/drivers/lib/libdriver.a
"$ld" --gc-sections -T/sdk/project/tlsr_tc32/B85/boot.link \
  -Map=GPIO_Demo.map "${objects[@]}" -o GPIO_Demo.elf \
  -L/sdk/chip/B85/drivers/lib -ldriver

# ELF32 little-endian executable, vendor TC32 architecture.
test "$(od -An -tx1 -N6 GPIO_Demo.elf | tr -d '[:space:]')" = 7f454c460101
test "$(od -An -tx1 -j16 -N2 GPIO_Demo.elf | tr -d '[:space:]')" = 0200
test "$(od -An -tx1 -j24 -N4 GPIO_Demo.elf | tr -d '[:space:]')" = 00000000
info=$("$objdump" -f GPIO_Demo.elf)
printf '%s\n' "$info"
grep -q 'file format elf32-littletc32' <<< "$info"
grep -Eq 'architecture:[[:space:]]*tc32([[:space:],]|$)' <<< "$info"
grep -Eq 'start address 0x0+$' <<< "$info"
sections=$("$objdump" -h GPIO_Demo.elf)
printf '%s\n' "$sections"
for section in vectors ram_code text bss; do
  grep -Eq "^[[:space:]]*[0-9]+[[:space:]]+\.${section}[[:space:]]" <<< "$sections"
done
"$nm" -u GPIO_Demo.elf > undefined.txt
if [ -s undefined.txt ]; then
  cat undefined.txt >&2
  echo 'Unexpected unresolved symbols in GPIO lab ELF' >&2
  exit 1
fi
"$nm" -n GPIO_Demo.elf > symbols.txt
awk '$3 == "__start" && $1 ~ /^0+$/ { found=1 } END { exit !found }' symbols.txt
"$size" -t GPIO_Demo.elf
# Parent validation consumes these standardized boundaries. No binary
# contents are exported: only named vendor linker symbols and map lines.
names='__start|__LOAD_FLASH|__LOAD_RAM|__LOAD_DUT|__SRAM_SIZE|_ramcode_size_align_256_|_rstored_|_retention_data_start_|_retention_data_end_|_start_data_|_end_data_|_start_bss_|_end_bss_|_bin_size_|_retention_use_size_div_16_'
echo FMH_B85_SYMBOLS_BEGIN
awk -v names="$names" '$3 ~ ("^(" names ")$")' symbols.txt
echo FMH_B85_SYMBOLS_END
echo FMH_B85_MAP_BEGIN
grep -E "[[:space:]]($names)([[:space:]=,)]|$)|PROVIDE[[:space:]]*\([[:space:]]*($names)([[:space:]=]|$)" GPIO_Demo.map || true
echo FMH_B85_MAP_END
echo 'PASS: unchanged non-radio GPIO demo built/linked; ELF and map are temporary, no image or device operation.'
