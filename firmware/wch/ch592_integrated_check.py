#!/usr/bin/env python3
"""Link-inspect opt-in CH592 neutral laboratory diagnostic, then discard ELF.

This is an isolated build qualification, no target execution, objcopy, flash
or artifact export. Stock vendor archives stay external to this repository.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_ble_example import (
    BLE, DEMO, DRIVER, SRC, require_clean_inputs, output, run, verify_object,
)
from check_vendor_example import LINKER
from check_lab_example import (
    verify_elf, RAM_START, RAM_END, FLASH_END, STACK_BYTES, within_region,
)

HERE = Path(__file__).resolve().parent
MAIN = HERE / 'ch592_integrated_main.c'
OWNER = HERE / 'ch592_integrated_owner.c'
NEUTRAL = HERE / 'wch_ble_lab_diagnostic.c'
OWNER_TEST = HERE / 'ch592_integrated_owner_test.c'

# Explicit allowlist derived from the stock Broadcaster .project/.cproject:
# no stock broadcaster application or Profile sources. HAL sleep is disabled,
# so KEY, LED, SLEEP modules are not needed. Remaining driver inventory uses
# the unmodified stock example's .cproject exclusions.
VENDOR_SOURCES = (
    SRC / 'Startup/startup_CH592.S', SRC / 'RVMSIS/core_riscv.c',
    BLE / 'LIB/ble_task_scheduler.S',
    BLE / 'HAL/MCU.c', BLE / 'HAL/RTC.c',
    *(DRIVER / f'CH59x_{name}.c' for name in
      ('adc', 'clk', 'flash', 'gpio', 'i2c', 'lcd', 'pwr', 'sys', 'uart1')),
)
ARCHIVES = (DRIVER / 'libISP592.a', BLE / 'LIB/LIBCH59xBLE.a')
INCLUDES = (DRIVER / 'inc', SRC / 'RVMSIS', BLE / 'HAL/include', BLE / 'LIB')
DEFINES = (
    '-DHAL_SLEEP=0', '-DHAL_KEY=0', '-DHAL_LED=0', '-DDCDC_ENABLE=0',
    '-DBLE_MAC=0', '-DBLE_SNV=0', '-DCLK_OSC32K=1',
    '-DTEM_SAMPLE=1', '-DBLE_CALIBRATION_ENABLE=1',
)
OPT_IN = ('-DFMH_CH592_INTEGRATED_LAB=1', '-DFMH_CH592_NEUTRAL_BLE_LAB=1')
EXPECTED_HEAP = 6 * 1024


def verify_symbols(elf, nm):
    if output([nm, '-u', elf]).strip():
        raise ValueError('Unresolved symbol in integrated target ELF')
    address = {}
    sizes = {}
    for line in output([nm, '-S', '-n', elf]).splitlines():
        p = line.split()
        if len(p) in (3, 4):
            try:
                address[p[-1]] = int(p[0], 16)
                if len(p) == 4:
                    sizes[p[-1]] = int(p[1], 16)
            except ValueError:
                continue
    a = address
    required = (
        '_start', 'main', '_highcode_vma_start', '_highcode_vma_end',
        '_highcode_lma', '_data_vma', '_edata', '_data_lma', '_sbss',
        '_ebss', '_eusrstack', 'fmh_ch592_integrated_status',
        'MEM_BUF', 'fmh_owner_sample', 'fmh_wch_diag_begin',
        'fmh_wch_diag_cancel', 'fmh_wch_diag_get_status',
        'CH59x_BLEInit', 'HAL_Init', 'HAL_TimeInit', 'BLE_LibInit',
        'TMOS_SystemProcess', 'TMOS_TimerInit', 'TMOS_ProcessEventRegister',
        'GAPRole_BroadcasterInit', 'GAPRole_BroadcasterStartDevice',
        'GAPRole_SetParameter', 'SetSysClock', 'GPIOB_ModeCfg',
        'mDelaymS', 'LLE_IRQHandler', 'g_LLE_IRQLibHandlerLocation',
        'RTC_IRQHandler', 'Ecall_M_Mode_Handler',
    )
    missing = set(required) - a.keys()
    if missing:
        raise ValueError(f'Missing integrated target symbols: {sorted(missing)}')
    if a['_start'] != 0 or a['_eusrstack'] != RAM_END:
        raise ValueError('Unexpected pinned entry or stack location')
    # GNU ld PROVIDE symbols may be absent when unreferenced. Use the same
    # pinned stack extent checked by the non-radio lab, without relaxing it.
    if '_susrstack' in a and a['_susrstack'] != RAM_END - STACK_BYTES:
        raise ValueError('Unexpected emitted stack base')
    if not (RAM_START == a['_highcode_vma_start'] <= a['_highcode_vma_end']
            <= a['_data_vma'] <= a['_edata'] <= a['_sbss'] <= a['_ebss']
            <= RAM_END - STACK_BYTES):
        raise ValueError('Static memory through BSS exceeds stack boundary')
    for start, end, lma in (('_highcode_vma_start', '_highcode_vma_end', '_highcode_lma'),
                            ('_data_vma', '_edata', '_data_lma')):
        if not 0 <= a[lma] <= a[lma] + (a[end] - a[start]) <= FLASH_END:
            raise ValueError('RAM initializer exceeds pinned FLASH region')
    for name, count in (('fmh_ch592_integrated_status', 4), ('MEM_BUF', EXPECTED_HEAP)):
        if not (sizes.get(name) == count and a[name] % 4 == 0
                and a['_sbss'] <= a[name] < a[name] + count <= a['_ebss']):
            raise ValueError(f'{name} not in expected aligned BSS reservation')
    for name in ('main', 'fmh_owner_sample', 'fmh_wch_diag_begin',
                 'fmh_wch_diag_cancel', 'CH59x_BLEInit', 'HAL_Init', 'TMOS_SystemProcess'):
        if not within_region(a[name], 1):
            raise ValueError(f'Symbol outside pinned image regions: {name}')
    for name in ('LLE_IRQHandler', 'RTC_IRQHandler', 'Ecall_M_Mode_Handler'):
        if not a['_highcode_vma_start'] <= a[name] < a['_highcode_vma_end']:
            raise ValueError(f'Interrupt handler not in vendor highcode: {name}')
    # These are explicit stock app or disabled vendor callback symbols,
    # not a general static claim about opaque SDK internals.
    disallowed = {'Broadcaster_Init', 'Broadcaster_ProcessEvent', 'Lib_Write_Flash',
                  'Lib_Read_Flash', 'CH59x_LowPower', 'HAL_SleepInit',
                  'HAL_KeyInit', 'HalLedUpdate', 'MacAddr'}
    if disallowed & a.keys():
        raise ValueError(f'Unexpected inactive application/HAL symbols: {sorted(disallowed & a.keys())}')
    print(f'Pinned BLE heap: {EXPECTED_HEAP} bytes')
    print(f'Static SRAM span through BSS: {a["_ebss"] - RAM_START} bytes')
    print(f'Nominal pinned stack reserve: {STACK_BYTES} bytes')
    print('Linker reservations only; runtime stack, RF behavior, timing and power remain untested.')


def build(root, cc, size, nm, host_cc):
    root = root.resolve(strict=True)
    require_clean_inputs(root)
    for path in (*VENDOR_SOURCES, *ARCHIVES, LINKER, DEMO / '.project'):
        if not (root / path).is_file():
            raise FileNotFoundError(path)
        run(['git', '-C', root, 'ls-files', '--error-unmatch', path.as_posix()])
    run([cc, '--version'])
    with tempfile.TemporaryDirectory(prefix='fmh-ch592-integrated-') as name:
        tmp = Path(name)
        host = tmp / 'owner_mock'
        run([host_cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-pedantic',
             '-fsanitize=undefined', '-fno-sanitize-recover=all', OWNER, OWNER_TEST,
             '-o', host])
        run([host])

        target = ['-march=rv32imac_zicsr_zifencei', '-mabi=ilp32']
        flags = [*target, '-std=gnu99', '-Os', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-fno-common',
                 '-Werror=attributes', '-Werror=implicit-function-declaration',
                 *DEFINES]
        for path in INCLUDES:
            flags.extend(['-I', root / path])

        abi = tmp / 'fast_interrupt.c'
        abi.write_text('__attribute__((interrupt("WCH-Interrupt-fast"))) '
                       'void probe_handler(void) {}\n')
        run([cc, *target, '-Werror=attributes', '-c', abi, '-o', tmp / 'abi.o'])
        # Use the same board configuration as the real link, but omit the
        # integrated opt-in. Assert the exact expected guard error.
        blocked = subprocess.run([str(x) for x in
                                  [cc, *flags, '-c', MAIN, '-o', tmp / 'guard.o']],
                                 text=True, capture_output=True)
        if blocked.returncode == 0 or 'Explicit bench-only opt-in required' not in blocked.stderr:
            raise ValueError('Integrated opt-in compile guard missing')

        objects = []
        sources = (MAIN, OWNER, NEUTRAL, *(root / p for p in VENDOR_SOURCES))
        for source in sources:
            obj = tmp / (source.stem + '.o')
            run([cc, *flags, *OPT_IN, '-c', source, '-o', obj])
            verify_object(obj)
            objects.append(obj)

        elf = tmp / 'ch592_integrated.elf'
        # Use exact external archives by filename (BLE uses uppercase LIB on
        # disk). Group them to resolve cyclic static SDK dependencies.
        run([cc, *target, '-nostartfiles', '--specs=nano.specs', '--specs=nosys.specs',
             '-T', root / LINKER, '-Wl,--gc-sections,--print-memory-usage',
             f'-Wl,-Map={tmp / "ch592_integrated.map"}',
             *objects, '-Wl,--start-group', *(root / p for p in ARCHIVES),
             '-lm', '-Wl,--end-group', '-o', elf])
        verify_elf(elf)
        verify_symbols(elf, nm)
        run([size, elf])
    print('PASS: integrated neutral laboratory ELF linked and inspected in temporary storage; '
          'never executed, exported or flashed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-root', type=Path, required=True)
    parser.add_argument('--cc', required=True)
    parser.add_argument('--size', required=True)
    parser.add_argument('--nm', required=True)
    parser.add_argument('--host-cc', default='gcc')
    args = parser.parse_args()
    build(args.sdk_root, args.cc, args.size, args.nm, args.host_cc)


if __name__ == '__main__':
    main()
