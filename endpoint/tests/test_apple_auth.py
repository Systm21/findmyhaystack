import hashlib
import json
import os
import subprocess
import sys
import types

import pytest

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]

from endpoint import mh_config  # noqa: E402
from register import apple_auth, coreadi  # noqa: E402

HEADERS = {'X-Apple-I-MD': 'otp', 'X-Apple-I-MD-M': 'machine', 'X-MMe-Client-Info': 'other'}


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(mh_config, 'CONFIG_PATH', str(tmp_path))
    monkeypatch.setattr(mh_config, 'getAppleAuth', lambda: 'auto')
    monkeypatch.setattr(coreadi, '_headers', None)
    monkeypatch.setattr(coreadi, '_last_resync', 0)
    return tmp_path


@pytest.fixture
def program(monkeypatch):
    """Replaces the emulator; answers[script name] is called with (args, env) and returns its output."""
    calls, answers = [], {}

    def run(command, env, check, text, timeout, capture_output):
        script, args = os.path.basename(command[1]), command[2:]
        calls.append((script, args, env))
        out = answers[script](args, env)
        if isinstance(out, Exception):
            raise out
        return types.SimpleNamespace(stdout=out or '', stderr='')

    monkeypatch.setattr(coreadi.subprocess, 'run', run)
    return types.SimpleNamespace(calls=calls, answers=answers)


def write(path, dsid):
    path.write_text(json.dumps({'dsid': dsid, 'searchPartyToken': 'token-' + dsid}))


def test_existing_anisette_login_keeps_working(data):
    assert apple_auth.method() is None
    write(data / 'auth.json', '1')
    assert apple_auth.method() == 'anisette'


def test_coreadi_login_is_preferred_and_can_be_switched_off(data, monkeypatch):
    write(data / 'auth.json', '1')
    write(data / 'auth_adi.json', '2')
    assert apple_auth.method() == 'coreadi'
    monkeypatch.setattr(mh_config, 'getAppleAuth', lambda: 'anisette')
    assert apple_auth.method() == 'anisette'


def test_configured_method_without_login_is_not_replaced_by_the_other(data, monkeypatch):
    write(data / 'auth.json', '1')
    monkeypatch.setattr(mh_config, 'getAppleAuth', lambda: 'coreadi')
    assert apple_auth.method() is None


def _login_answers(program, data, token='secret-token'):
    def provision(args, env):
        (data / 'macos-adi' / 'identity.json').write_text('{"client_info": "<macOS;13.1>", "serial": "C02"}')

    def probe(args, env):
        with open(args[args.index('--save-session') + 1], 'w') as f:
            json.dump({'dsid': '42', 'searchPartyToken': token}, f)

    program.answers.update({'mac_anisette.py': provision, 'auth_probe.py': probe})


def test_login_stores_the_token_and_hides_the_password(data, program):
    (data / 'CoreADI.x86_64').write_bytes(b'x')
    write(data / 'auth.json', '1')
    before = (data / 'auth.json').read_text()
    _login_answers(program, data)

    coreadi.login('me@example.com', 'pässword', sms=True)

    assert json.loads((data / 'auth_adi.json').read_text()) == {'dsid': '42', 'searchPartyToken': 'secret-token'}
    assert (data / 'auth.json').read_text() == before
    assert not (data / 'macos-adi-session.json').exists()
    # Apple refuses the client info os-findmy-e stores by default
    assert json.loads((data / 'macos-adi' / 'identity.json').read_text()) == {'client_info': coreadi.CLIENT_INFO, 'serial': 'C02'}
    script, args, env = program.calls[-1]
    assert script == 'auth_probe.py' and args[args.index('--sms') + 1] == '0'
    assert env['APPLE_PASSWORD'] == 'pässword' and env['COREADI_PATH'] == str(data / 'CoreADI.x86_64')
    assert not any('pässword' in a or 'example.com' in a for _, all_args, _ in program.calls for a in all_args)
    assert 'APPLE_PASSWORD' not in os.environ


def test_login_again_uses_the_same_machine(data, program):
    (data / 'CoreADI.x86_64').write_bytes(b'x')
    _login_answers(program, data)
    coreadi.login('a', 'b', sms=False)
    coreadi.login('a', 'b', sms=False)
    assert [c[0] for c in program.calls] == ['mac_anisette.py', 'auth_probe.py', 'auth_probe.py']
    assert '--sms' not in program.calls[-1][1]


@pytest.mark.parametrize('token', ['', None])
def test_failed_login_keeps_the_old_one(data, program, token):
    (data / 'CoreADI.x86_64').write_bytes(b'x')
    write(data / 'auth_adi.json', 'old')
    _login_answers(program, data, token)
    with pytest.raises(coreadi.CoreAdiError):
        coreadi.login('a', 'b', sms=False)
    program.answers['auth_probe.py'] = lambda args, env: subprocess.CalledProcessError(1, 'x')
    with pytest.raises(coreadi.CoreAdiError, match='see the messages above'):
        coreadi.login('a', 'b', sms=False)
    assert json.loads((data / 'auth_adi.json').read_text())['dsid'] == 'old'


def test_headers_are_reused_for_30_seconds(data, program, monkeypatch):
    program.answers['mac_anisette.py'] = lambda args, env: json.dumps(HEADERS)
    now = [3000]
    monkeypatch.setattr(coreadi.time, 'time', lambda: now[0])
    first = coreadi.generate_headers()
    assert first['X-Apple-I-MD'] == 'otp' and first['X-MMe-Client-Info'] == coreadi.CLIENT_INFO
    now[0] = 3029
    coreadi.generate_headers()
    assert len(program.calls) == 1
    now[0] = 3030
    coreadi.generate_headers()
    assert len(program.calls) == 2


class Response:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)


def _fetch(monkeypatch, statuses):
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs)
        return Response(statuses[len(sent) - 1])

    monkeypatch.setattr(apple_auth.requests, 'post', post)
    return sent


@pytest.mark.parametrize('outcome, requests_sent', [('revived', 2), ('accepted', 1), ('refused', 1)])
def test_refused_request_is_repeated_only_after_a_helpful_resync(data, program, monkeypatch, outcome, requests_sent):
    write(data / 'auth_adi.json', '7')
    (data / 'macos-adi').mkdir()
    (data / 'macos-adi' / 'identity.json').write_text('{}')
    program.answers['mac_anisette.py'] = lambda args, env: json.dumps(HEADERS)
    program.answers['resync.py'] = lambda args, env: '{"stage": "round"}\n' + json.dumps({'summary': [outcome]}) + '\n'
    sent = _fetch(monkeypatch, [401, 200])
    if outcome == 'revived':
        assert apple_auth.fetch_reports(['key']).status_code == 200
        assert sent[0]['auth'] == ('7', 'token-7') and sent[0]['json']['search'][0]['ids'] == ['key']
    else:
        with pytest.raises(RuntimeError):
            apple_auth.fetch_reports(['key'])
    assert len(sent) == requests_sent
    # not again within 10 minutes
    assert coreadi.resync() is False
    assert [c[0] for c in program.calls].count('resync.py') == 1


def test_anisette_login_does_not_touch_coreadi(data, program, monkeypatch):
    write(data / 'auth.json', '1')
    monkeypatch.setattr(apple_auth, '_headers', lambda used: {'used': used})
    sent = _fetch(monkeypatch, [401])
    with pytest.raises(RuntimeError):
        apple_auth.fetch_reports(['key'])
    assert sent[0]['headers'] == {'used': 'anisette'} and program.calls == []


def test_fetch_without_login(data):
    with pytest.raises(apple_auth.NotLoggedIn):
        apple_auth.fetch_reports(['key'])


def test_library_is_taken_out_of_the_installer_and_checked(data, program, monkeypatch):
    def fetch(args, env):
        target = os.path.join(args[args.index('--dest') + 1], *coreadi.LIBRARY_IN_INSTALLER.split('/'))
        os.makedirs(os.path.dirname(target))
        with open(target, 'wb') as f:
            f.write(b'library')

    program.answers['fetch_mac_coreadi.py'] = fetch
    with pytest.raises(coreadi.CoreAdiError, match='not the expected'):
        coreadi.install_library()
    assert not coreadi.has_library()
    monkeypatch.setattr(coreadi, 'LIBRARY_SHA256', hashlib.sha256(b'library').hexdigest())
    coreadi.install_library()
    assert (data / 'CoreADI.x86_64').read_bytes() == b'library'


def test_the_emulator_knows_the_library():
    with open(os.path.join(coreadi.TOOLS, 'machoadi', 'adi_run.py'), encoding='utf-8') as f:
        assert coreadi.LIBRARY_SHA256 in f.read()
