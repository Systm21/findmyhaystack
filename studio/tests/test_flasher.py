"""Flashing without hardware: OpenOCD is replaced by canned answers."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from fmh_studio import flasher  # noqa: E402

LOCKED_OUTPUT = ['****** WARNING ******', 'nRF52 device has AP lock engaged (see UICR APPROTECT register).']


class FakeChip:
    def __init__(self, part, locked=False, unlockable=True):
        self.part, self.locked, self.unlockable, self.commands = part, locked, unlockable, []

    def openocd(self, hardware, commands, log):
        self.commands.append(commands)
        if 'nrf52_recover' in commands:
            self.locked = not self.unlockable
            return 0
        if self.locked:
            for line in LOCKED_OUTPUT:
                log(line)
            return 1
        if 'mdw' in commands:
            log(f'0x10000100: {self.part:08x} ')
        return 0

    @property
    def erased(self):
        return any('mass_erase' in c for c in self.commands)


def flash(monkeypatch, chip, hardware):
    monkeypatch.setattr(flasher, '_openocd', chip.openocd)
    monkeypatch.setattr(flasher, 'build_firmware', lambda tag: (b'firmware', []))
    flasher.flash_nrf({'hardware': hardware}, lambda line: None)


@pytest.mark.parametrize('hardware, part', [('nrf52810', 0x52810), ('nrf52810', 0x52832), ('nrf52', 0x52832)])
def test_fitting_chip_is_flashed(monkeypatch, hardware, part):
    chip = FakeChip(part)
    flash(monkeypatch, chip, hardware)
    assert chip.erased


@pytest.mark.parametrize('hardware, part', [('nrf52', 0x52810), ('nrf52810', 0x52840)])
def test_wrong_chip_is_not_erased(monkeypatch, hardware, part):
    chip = FakeChip(part)
    with pytest.raises(flasher.FlashError, match=f'nRF{part:X}'):
        flash(monkeypatch, chip, hardware)
    assert not chip.erased


def test_protected_chip_is_unlocked_first(monkeypatch):
    chip = FakeChip(0x52810, locked=True)
    flash(monkeypatch, chip, 'nrf52810')
    assert chip.erased


def test_chip_that_stays_protected(monkeypatch):
    chip = FakeChip(0x52810, locked=True, unlockable=False)
    with pytest.raises(flasher.FlashError, match='unlocked'):
        flash(monkeypatch, chip, 'nrf52810')
    assert not chip.erased


def test_check_reports_the_wrong_chip(monkeypatch):
    monkeypatch.setattr(flasher, '_openocd', FakeChip(0x52810).openocd)
    lines = []
    assert not flasher.check_stlink('nrf52', lines.append)
    assert 'nRF52810' in lines[-1]
    assert flasher.check_stlink('nrf52810', lines.append)


def test_nrf51_is_not_asked_for_its_type(monkeypatch):
    chip = FakeChip(0)
    flash(monkeypatch, chip, 'nrf51')
    assert chip.erased and not any('mdw' in c for c in chip.commands)


def test_unreadable_part_is_no_reason_to_refuse():
    assert flasher.nrf52_part('0x10000100: ffffffff') is None
    assert flasher.wrong_chip('nrf52810', None) is None
