"""Round-trip tests for the Google Find Hub service (no network access needed).

Run from the repository root:  python -m pytest endpoint/tests
"""
import hashlib
import os
import sys
import time

import pytest

ENDPOINT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ENDPOINT)

import google_service  # noqa: E402

google_service.prepare_environment(os.path.join(ENDPOINT, 'tests', 'unused_secrets.json'), headless=True)


def _location_bytes(lat, lon):
    from ProtoDecoders import DeviceUpdate_pb2
    loc = DeviceUpdate_pb2.Location()
    loc.latitude = int(lat * 1e7)
    loc.longitude = int(lon * 1e7)
    loc.altitude = 412
    return loc.SerializeToString()


@pytest.fixture
def service(tmp_path, monkeypatch):
    eik = os.urandom(32)
    import NovaApi.ExecuteAction.LocateTracker.decrypt_locations as dl
    monkeypatch.setattr(dl, 'retrieve_identity_key', lambda registration: eik)
    svc = google_service.GoogleFindMyService(str(tmp_path / 's.json'), str(tmp_path / 'h.json'))
    svc.test_eik = eik
    return svc


def _device_update(eik, foreign=True, mcu=True):
    from FMDNCrypto.eid_generator import generate_eid
    from FMDNCrypto.foreign_tracker_cryptor import encrypt
    from KeyBackup.cloud_key_decryptor import encrypt_aes_gcm
    from ProtoDecoders import DeviceUpdate_pb2
    from SpotApi.CreateBleDevice.config import mcu_fast_pair_model_id

    update = DeviceUpdate_pb2.DeviceUpdate()
    info = update.deviceMetadata.information
    if mcu:
        info.deviceRegistration.fastPairModelId = mcu_fast_pair_model_id
    rl = info.locationInformation.reports.recentLocationAndNetworkLocations

    # report of a foreign Android phone, encrypted with the static EID of the tag
    eid = generate_eid(eik, 0)
    encrypted, sx = encrypt(_location_bytes(47.3456, 8.7123), os.urandom(20), eid)
    report = rl.networkLocations.add()
    report.status = 2  # CROWDSOURCED
    report.geoLocation.encryptedReport.publicKeyRandom = sx
    report.geoLocation.encryptedReport.encryptedLocation = encrypted
    report.geoLocation.accuracy = 25
    rl.networkLocationTimestamps.add().seconds = int(time.time()) - 60

    # own report (AES-GCM with sha256(EIK))
    rl.recentLocation.geoLocation.encryptedReport.encryptedLocation = encrypt_aes_gcm(
        hashlib.sha256(eik).digest(), _location_bytes(47.5, 8.5))
    rl.recentLocation.geoLocation.encryptedReport.isOwnReport = True
    rl.recentLocation.status = 1  # LAST_KNOWN
    rl.recentLocationTimestamp.seconds = int(time.time())
    return update


def test_decrypts_foreign_and_own_reports(service):
    reports = service._decrypt('cid', _device_update(service.test_eik))
    assert len(reports) == 2
    foreign = [r for r in reports if not r['own']][0]
    own = [r for r in reports if r['own']][0]
    assert foreign['lat'] == pytest.approx(47.3456, abs=1e-6)
    assert foreign['lon'] == pytest.approx(8.7123, abs=1e-6)
    assert foreign['accuracy'] == 25
    assert own['lat'] == pytest.approx(47.5)
    assert all(r['network'] == 'google' for r in reports)


def test_history_deduplicates_and_filters(service):
    reports = service._decrypt('cid', _device_update(service.test_eik))
    assert service._store('cid', reports) == 2
    assert service._store('cid', reports) == 0
    old = dict(reports[0], timestamp=int(time.time()) - 3 * 86400)
    service._store('cid', [old])
    results, errors = service.get_reports(['cid'], days=1, refresh=False)
    assert len(results) == 2 and errors == {}
    results, _ = service.get_reports(['cid'], days=7, refresh=False)
    assert len(results) == 3
    assert results[0]['timestamp'] >= results[-1]['timestamp']


def test_fcm_answer_is_routed_to_waiting_request(service):
    import threading
    from ProtoDecoders import DeviceUpdate_pb2
    pending = {'event': threading.Event(), 'result': None}
    service._pending['uuid-1'] = pending
    update = DeviceUpdate_pb2.DeviceUpdate()
    update.fcmMetadata.requestUuid = 'uuid-1'
    service._on_fcm_message(update.SerializeToString().hex())
    assert pending['event'].is_set()
    assert pending['result'].fcmMetadata.requestUuid == 'uuid-1'


def test_semantic_reports_are_skipped(service):
    from ProtoDecoders import DeviceUpdate_pb2
    update = DeviceUpdate_pb2.DeviceUpdate()
    rl = update.deviceMetadata.information.locationInformation.reports.recentLocationAndNetworkLocations
    rl.recentLocation.semanticLocation.locationName = 'Home'
    rl.recentLocationTimestamp.seconds = 1
    assert service._decrypt('cid', update) == []


def test_not_configured(service):
    assert not service.is_configured()
    with pytest.raises(google_service.GoogleNotConfigured):
        service.list_devices()
