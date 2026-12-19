"""Sending intervals: from the settings of a tag to the bytes the firmware reads."""
import os
import struct
import sys

import pytest

sys.path[:0] = [os.path.join(os.path.dirname(__file__), '..'), os.path.join(os.path.dirname(__file__), '..', '..')]
import patch_firmware  # noqa: E402
from fmh_studio import flasher, keys  # noqa: E402
from fmh_studio.api import Api, _public_tag  # noqa: E402

BLANK = b'SD' * 50 + patch_firmware.APPLE_MARKER + bytes(49 * 28) + patch_firmware.GOOGLE_MARKER \
    + patch_firmware.CONFIG_MARKER + bytes(48)
APPLE = {'keys': [{'public': 'B' + 'A' * 37 + '==', 'hashed': 'h'}]}
GOOGLE = {'eid': '11' * 20}


def flashed_bytes(firmware):
    """(Google ms, Apple ms, seconds per network) as main.c reads them, offsets 56..61."""
    return struct.unpack_from('<HHH', firmware, firmware.index(patch_firmware.CONFIG_MARKER) + 56)


def tag(apple=APPLE, google=GOOGLE, **more):
    return {'id': 't', 'name': 'Tag', 'hardware': 'nrf51', 'apple': apple, 'google': google, **more}


@pytest.fixture
def build(monkeypatch, tmp_path):
    path = tmp_path / 'nrf51_firmware.bin'
    path.write_bytes(BLANK)
    monkeypatch.setattr(flasher.paths, 'firmware_file', lambda name: str(path))
    return lambda t: flashed_bytes(flasher.build_firmware(t)[0])


def test_defaults_are_those_of_the_firmware(build):
    assert build(tag()) == (1000, 1000, 10)
    assert build(tag(google=None)) == (0, 5000, 0)
    assert build(tag(apple=None)) == (2000, 0, 0)


def test_chosen_settings_reach_the_firmware(build):
    power = {'googleInterval': 500, 'appleInterval': 1000, 'networkInterval': 30, 'battery': 'CR2477'}
    assert build(tag(power=power)) == (500, 1000, 30)


def test_tags_in_use_keep_what_they_send(build):
    # chosen before version 1.3.0, not flashed yet: only the rest is recommended
    assert build(tag(power={'googleInterval': 200, 'battery': 'CR2477'})) == (200, 1000, 10)
    # flashed before 1.3.0 without choosing anything: the old defaults
    assert build(tag(flashed=1, flashedPower={'googleInterval': 200})) == (200, 2000, 10)
    assert build(tag(flashed=1, flashedPower={'googleInterval': 200}, google=None)) == (0, 5000, 0)
    # flashed with 1.3.0
    old = {'googleInterval': 200, 'appleInterval': 2000, 'networkInterval': 30}
    assert build(tag(flashed=1, flashedPower=old)) == (200, 2000, 30)
    assert build(tag(flashed=1, flashedPower=old, power={**old, 'googleInterval': 500, 'battery': 'CR2032'})) == (500, 2000, 30)


def test_network_interval_that_is_no_longer_offered(build):
    old = {'googleInterval': 200, 'appleInterval': 2000, 'networkInterval': 5}
    t = tag(flashed=1, flashedPower=old, power={**old, 'battery': 'CR2032'})
    assert build(t) == (200, 2000, 10)
    assert _public_tag(t)['flashedPower']['networkInterval'] == 5  # so the Studio suggests to flash it again


def test_flashing_again_with_other_settings_keeps_the_identity(build, monkeypatch):
    rolling = {'eik': bytes(range(32)).hex(), 'pairDate': 1000, 'rolling': True, 'id': 'g1'}
    apple = {'keys': [{'public': chr(66 + i) + 'A' * 37 + '==', 'private': f'p{i}'} for i in range(3)], 'interval': 15}
    t = tag(apple=apple, google=rolling, appId=7, color='#0A84FF', flashed=1, flashedPower={'googleInterval': 200})

    def image(now):
        monkeypatch.setattr(patch_firmware.time, 'time', lambda: now)
        firmware = flasher.build_firmware(t)[0]
        config = firmware.index(patch_firmware.CONFIG_MARKER)
        clock, = struct.unpack_from('<I', firmware, config + 20)
        # everything but the clock and the sending settings
        return firmware[:config + 20] + firmware[config + 24:config + 56] + firmware[config + 62:], clock, flashed_bytes(firmware)

    in_app = keys.app_import_entry(t)
    before, clock_before, sends_before = image(now=5000)
    t['power'] = {'googleInterval': 1000, 'appleInterval': 1000, 'networkInterval': 20, 'battery': 'CR2032'}
    after, clock_after, sends_after = image(now=9000)
    assert before == after
    assert keys.app_import_entry(t) == in_app
    assert (sends_before, sends_after) == ((200, 2000, 10), (1000, 1000, 20))
    assert (clock_before, clock_after) == (4000, 8000)  # the clock of the Google IDs goes on in step


def test_unknown_values_fall_back_to_the_default():
    power = flasher.power_settings(tag(power={'googleInterval': 7, 'networkInterval': 0, 'battery': 'potato', 'x': 1}))
    assert power == flasher.default_power(tag())


def test_rolling_google_keys_keep_their_place(build):
    firmware = patch_firmware.patch_nrf_firmware(
        BLANK, apple_keys=[bytes([1]) * 28, bytes([2]) * 28], apple_interval_minutes=15, google_eik=bytes(range(32)), google_pair_date=100,
        now=1100, google_interval_ms=200, apple_adv_interval_ms=5000, network_interval_s=5)[0]
    block = firmware[firmware.index(patch_firmware.CONFIG_MARKER) + 16:]
    assert struct.unpack_from('<BBHI', block) == (1, 0, 15, 1000)
    assert block[8:40] == bytes(range(32))
    assert flashed_bytes(firmware) == (200, 5000, 5)
    assert len(firmware) == len(BLANK)


@pytest.mark.parametrize('options', [{'apple_adv_interval_ms': 50}, {'apple_adv_interval_ms': 10001}, {'network_interval_s': 1},
                                     {'network_interval_s': 61}, {'google_interval_ms': 99}])
def test_impossible_intervals_are_refused(options):
    with pytest.raises(patch_firmware.PatchError):
        patch_firmware.patch_nrf_firmware(BLANK, apple_keys=[bytes([1]) * 28], google_eid=bytes([2]) * 20, **options)


def test_studio_knows_what_the_tag_still_sends():
    assert _public_tag(tag())['flashedPower'] is None
    # flashed with Studio 0.2.5 to 1.2.0, where only the Google interval could be set
    assert _public_tag(tag(flashed=1, flashedPower={'googleInterval': 500}))['flashedPower'] == {
        'googleInterval': 500, 'appleInterval': 2000, 'networkInterval': 10}


def test_set_power_changes_one_setting_and_refuses_others():
    class Store:
        tag = tag()

        def get(self, _):
            return self.tag

        def save(self, changed):
            self.tag = changed

    api = Api.__new__(Api)
    api._store = Store()
    assert api.set_power('t', {'networkInterval': 20})['tag']['power'] == {
        'googleInterval': 1000, 'appleInterval': 1000, 'networkInterval': 20, 'battery': 'CR2032'}
    assert not api.set_power('t', {'networkInterval': 5})['ok']
    assert not api.set_power('t', {'name': 'x'})['ok']
    assert api._store.tag['power']['networkInterval'] == 20

