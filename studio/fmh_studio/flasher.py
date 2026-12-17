"""Builds the tag firmware and flashes it: nRF51/nRF52 with an ST-Link (OpenOCD), ESP32 over USB (esptool)."""
import os
import re
import subprocess
import sys
import tempfile

from . import paths

NRF_TARGETS = {'nrf51': 'target/nrf51.cfg', 'nrf52810': 'target/nrf52.cfg', 'nrf52': 'target/nrf52.cfg'}
# The nRF52 chips name themselves (FICR INFO.PART). Which of them each firmware runs on:
NRF52_PART_REGISTER = '0x10000100'
NRF52_FIRMWARE_PARTS = {'nrf52810': {0x52805, 0x52810, 0x52811, 0x52832}, 'nrf52': {0x52832}}
LOCKED = 'AP lock engaged'  # what OpenOCD's nrf52.cfg says about a protected chip
NRF_NAMES = {'nrf51': 'nRF51', 'nrf52810': 'nRF52810', 'nrf52': 'nRF52832'}
ESP32_PARTS = [('0x1000', 'esp32/bootloader.bin'), ('0x8000', 'esp32/partitions.bin'),
               ('0x10000', 'esp32/firmware.bin')]
ESP32_KEYS_OFFSET = '0x110000'


class FlashError(Exception):
    pass


def _patcher():
    """patch_firmware.py from the repository (or the bundle)."""
    for folder in (paths.resource_dir(), paths.REPO_DIR):
        if os.path.isfile(os.path.join(folder, 'patch_firmware.py')):
            if folder not in sys.path:
                sys.path.insert(0, folder)
            break
    import patch_firmware
    return patch_firmware


def firmware_status():
    """Which firmware files and tools are available."""
    return {
        'nrf51': paths.firmware_file('nrf51_firmware.bin') is not None,
        'nrf52810': paths.firmware_file('nrf52810_firmware.bin') is not None,
        'nrf52': paths.firmware_file('nrf52_firmware.bin') is not None,
        'esp32': all(paths.firmware_file(name) for _, name in ESP32_PARTS),
        'openocd': paths.openocd_executable() is not None,
    }


def _apple_keys(tag):
    import base64
    return [base64.b64decode(k['public']) for k in ((tag.get('apple') or {}).get('keys') or [])]


# Battery choices of the Studio (nominal capacity in mAh) and the intervals it offers
BATTERIES = {'CR2032': 225, 'CR2450': 620, 'CR2477': 1000, '2xAAA': 1000, '2xAA': 2500}
GOOGLE_INTERVALS_MS = (100, 200, 500, 1000, 2000)
APPLE_INTERVALS_MS = (500, 1000, 2000, 5000)
# With both networks: how long each one is sent before the other. Not 5 s: a full turn would take 10 s, and Android phones
# with the screen off listen every 10.24 s, so a phone could hit the silent half again and again.
NETWORK_INTERVALS_S = (10, 20, 30)
POWER_CHOICES = {'googleInterval': GOOGLE_INTERVALS_MS, 'appleInterval': APPLE_INTERVALS_MS,
                 'networkInterval': NETWORK_INTERVALS_S, 'battery': BATTERIES}
# What tags flashed before the interval was adjustable (Studio < 0.2.5) send
LEGACY_FLASHED_POWER = {'googleInterval': 2000}


def _has_both(tag):
    return bool(tag.get('apple') and tag.get('google'))


def default_power(tag):
    """
    The recommended settings, the same as in the firmware. Google asks for at least one advertisement every
    2 seconds. With both networks each one is silent half of the time, so 1 second sends as many.
    """
    if _has_both(tag):
        return {'googleInterval': 1000, 'appleInterval': 1000, 'networkInterval': 10, 'battery': 'CR2032'}
    return {'googleInterval': 2000, 'appleInterval': 5000, 'networkInterval': 10, 'battery': 'CR2032'}


def power_settings(tag):
    """
    The power settings of a tag: as chosen, else as it was flashed, else the recommended ones. So a new
    recommendation does not change the tags that are already in use.
    """
    power = default_power(tag)
    for settings in (flashed_settings(tag), tag.get('power')):
        power.update({k: v for k, v in (settings or {}).items() if v in POWER_CHOICES.get(k, ())})
    return power


def sent_settings(tag):
    """The part of the power settings that is flashed onto the tag."""
    return {k: v for k, v in power_settings(tag).items() if k != 'battery'}


def flashed_settings(tag):
    """What the tag sends since it was flashed, None if it never was."""
    if not tag.get('flashed'):
        return None
    # Before version 1.3.0 only the Google interval was stored, the rest was fixed in the firmware
    fixed = {'appleInterval': 2000 if _has_both(tag) else 5000, 'networkInterval': 10}
    return {**fixed, **(tag.get('flashedPower') or LEGACY_FLASHED_POWER)}


def build_firmware(tag):
    """
    The firmware image for this tag (nRF: patched binary, ESP32: key partition) and log lines.
    For rolling Google tags the tag clock is set to now, so flash the result right away.
    """
    patcher = _patcher()
    google = tag.get('google') or {}
    apple = tag.get('apple') or {}
    eid = bytes.fromhex(google['eid']) if google.get('eid') and not google.get('rolling') else None
    try:
        if tag['hardware'] == 'esp32':
            if google.get('rolling'):
                raise FlashError('Rolling Google keys are not supported on the ESP32 yet')
            return patcher.build_esp32_key_partition(_apple_keys(tag), eid), ['ESP32 key partition built']
        source = paths.firmware_file(f"{tag['hardware']}_firmware.bin")
        if not source:
            raise FlashError(f"The {NRF_NAMES[tag['hardware']]} firmware is missing in this build of the Studio")
        with open(source, 'rb') as f:
            firmware = f.read()
        power = power_settings(tag)
        return patcher.patch_nrf_firmware(
            firmware,
            apple_keys=_apple_keys(tag),
            apple_interval_minutes=apple.get('interval') or 0,
            google_eid=eid,
            google_eik=bytes.fromhex(google['eik']) if google.get('rolling') else None,
            google_pair_date=google.get('pairDate') if google.get('rolling') else None,
            google_interval_ms=power['googleInterval'],
            apple_adv_interval_ms=power['appleInterval'],
            network_interval_s=power['networkInterval'])
    except patcher.PatchError as e:
        raise FlashError(str(e))


def _run(command, log, cwd=None):
    """Runs a tool and streams its output into log(line). Returns the exit code."""
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd,
                               text=True, encoding='utf-8', errors='replace', creationflags=flags)
    for line in process.stdout:
        line = line.rstrip()
        if line:
            log(line)
    return process.wait()


# ST-Link setups, tried in this order: current OpenOCD (st-link driver, needs ST-Link firmware V2J24+),
# then the old HLA driver, which also talks to clones with old firmware
_STLINK_SETUPS = [
    ['-f', 'interface/stlink.cfg', '-c', 'transport select swd'],
    ['-f', 'interface/stlink-hla.cfg', '-c', 'transport select hla_swd'],
    ['-f', 'interface/stlink.cfg', '-c', 'transport select hla_swd'],  # OpenOCD 0.11 and older
]
_working_setup = None


def _openocd(hardware, commands, log):
    global _working_setup
    exe = paths.openocd_executable()
    if not exe:
        raise FlashError('OpenOCD was not found. It is bundled with the Windows build of the Studio.')
    setups = [_working_setup] if _working_setup else _STLINK_SETUPS
    code = 1
    for setup in setups:
        output = []

        def collect(line):
            output.append(line)
            log(line)

        code = _run([exe] + setup + ['-c', 'set WORKAREASIZE 0x4000', '-f', NRF_TARGETS[hardware],
                                     '-c', commands], collect)
        text = '\n'.join(output)
        if code == 0:
            _working_setup = setup
            return 0
        if LOCKED in text:  # connected, the chip just refuses
            _working_setup = setup
            return code
        if 'open failed' in text or 'No device found' in text:
            log('No ST-Link found. Is it plugged in and is its driver installed?')
            return code
        if setup is not setups[-1]:
            log('Trying another ST-Link mode …')
    return code


def nrf52_part(output):
    """The chip type in OpenOCD's answer to 'mdw 0x10000100', e.g. 0x52810. None if it is not in there."""
    match = re.search(rf'{NRF52_PART_REGISTER}:\s*([0-9a-fA-F]{{8}})\b', output)
    part = int(match.group(1), 16) if match else None
    return part if part not in (0, 0xFFFFFFFF) else None


def wrong_chip(hardware, part):
    """What to tell the user if the firmware for this hardware does not run on the chip, else None."""
    if part is None or part in NRF52_FIRMWARE_PARTS[hardware]:
        return None
    fitting = [NRF_NAMES[h] for h, parts in NRF52_FIRMWARE_PARTS.items() if part in parts]
    hint = f'Create the tag again with the hardware {fitting[0]}.' if fitting else 'There is no firmware for it yet.'
    return f'This chip is an nRF{part:X}, the {NRF_NAMES[hardware]} firmware does not run on it. {hint}'


def _nrf52_probe(hardware, log):
    """Asks an nRF52 what it is, without changing it. Returns (answered, locked, part)."""
    output = []

    def collect(line):
        output.append(line)
        log(line)

    code = _openocd(hardware, f'init; halt; mdw {NRF52_PART_REGISTER}; resume; exit', collect)
    text = '\n'.join(output)
    return code == 0, LOCKED in text, nrf52_part(text)


def check_stlink(hardware, log):
    """Connects to the chip without changing it. Returns True if it answered and fits the hardware."""
    if hardware not in NRF52_FIRMWARE_PARTS:
        return _openocd(hardware, 'init; halt; resume; exit', log) == 0
    answered, locked, part = _nrf52_probe(hardware, log)
    if locked:
        log('The wiring is fine. The chip is protected against reading; "Flash Tag" erases and unlocks it.')
        return True
    problem = wrong_chip(hardware, part)
    if problem:
        log(problem)
    return answered and not problem


def _prepare_nrf52(hardware, log):
    """Before anything is erased: unlocks a protected chip and refuses a firmware that does not run on it."""
    answered, locked, part = _nrf52_probe(hardware, log)
    if locked:
        log('The chip is protected. Erasing and unlocking it …')
        _openocd(hardware, 'init; nrf52_recover; exit', log)
        answered, locked, part = _nrf52_probe(hardware, log)
        if locked:
            raise FlashError('The chip could not be unlocked. Disconnect it from the ST-Link for a moment and try again.')
    if not answered:
        raise FlashError('The chip does not answer – see the log. Check the wiring and that the ST-Link driver is installed.')
    problem = wrong_chip(hardware, part)
    if problem:
        raise FlashError(problem)


def flash_nrf(tag, log):
    image, lines = build_firmware(tag)
    for line in lines:
        log(line)
    if tag['hardware'] in NRF52_FIRMWARE_PARTS:
        _prepare_nrf52(tag['hardware'], log)
    with tempfile.TemporaryDirectory(prefix='fmh-') as tmp:
        path = os.path.join(tmp, 'firmware.bin').replace('\\', '/')
        with open(path, 'wb') as f:
            f.write(image)
        log('Erasing the chip and writing the firmware …')
        code = _openocd(tag['hardware'], f'init; halt; nrf5 mass_erase; program {{{path}}} 0x0 verify; reset; exit', log)
    if code != 0:
        raise FlashError('Flashing failed – see the log. Check the wiring and that the ST-Link driver is installed.')


def serial_ports():
    from serial.tools import list_ports
    return [{'device': p.device, 'description': p.description} for p in list_ports.comports()]


class _LineWriter:
    """File-like object that forwards esptool's output line by line."""

    def __init__(self, log):
        self.log = log
        self.buffer = ''

    def write(self, text):
        self.buffer += text.replace('\r', '\n')
        while '\n' in self.buffer:
            line, self.buffer = self.buffer.split('\n', 1)
            if line.strip():
                self.log(line.strip())

    def flush(self):
        pass


def flash_esp32(tag, port, log):
    import contextlib
    import esptool
    image, lines = build_firmware(tag)
    for line in lines:
        log(line)
    files = []
    for offset, name in ESP32_PARTS:
        path = paths.firmware_file(name)
        if not path:
            raise FlashError(f'{name} is missing in this build of the Studio')
        files += [offset, path]
    with tempfile.TemporaryDirectory(prefix='fmh-') as tmp:
        keys = os.path.join(tmp, 'keys.bin')
        with open(keys, 'wb') as f:
            f.write(image)
        args = ['--chip', 'esp32', '--port', port, '--baud', '460800', 'write-flash'] + files + [ESP32_KEYS_OFFSET, keys]
        writer = _LineWriter(log)
        try:
            with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                esptool.main(args)
        except SystemExit as e:
            if e.code not in (0, None):
                raise FlashError('Flashing failed – see the log.')
        except Exception as e:
            raise FlashError(f'Flashing failed: {e}')
