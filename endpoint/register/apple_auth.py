"""Which Apple login the endpoint uses: an Anisette server (auth.json) or CoreADI (auth_adi.json)."""
import json
import logging
import os

import requests

from endpoint import mh_config
from . import coreadi

logger = logging.getLogger()

ANISETTE = 'anisette'
COREADI = 'coreadi'
FETCH_URL = 'https://gateway.icloud.com/acsnservice/fetch'


class NotLoggedIn(Exception):
    pass


def auth_file(method):
    return mh_config.getCoreAdiAuthFile() if method == COREADI else mh_config.getConfigFile()


def method():
    """The login in use, or None if there is none yet. 'auto' prefers CoreADI, the newer one."""
    wanted = mh_config.getAppleAuth()
    for candidate in (COREADI, ANISETTE):
        if wanted in ('auto', candidate) and os.path.isfile(auth_file(candidate)):
            return candidate
    return None


def _headers(used):
    if used == COREADI:
        return coreadi.generate_headers()
    from .pypush_gsa_icloud import generate_anisette_headers
    return generate_anisette_headers()


def fetch_reports(ids):
    """Asks Apple for the encrypted location reports of the given hashed keys."""
    used = method()
    if used is None:
        raise NotLoggedIn('Not logged in to Apple. Run: docker exec -it <container> python endpoint/apple_login.py')
    with open(auth_file(used)) as f:
        auth = json.load(f)
    # The date is always 1, it has no effect
    data = {'search': [{'startDate': 1, 'ids': list(ids)}]}

    def post():
        return requests.post(FETCH_URL, auth=(auth['dsid'], auth['searchPartyToken']), headers=_headers(used),
                             json=data, timeout=(10, 60))

    response = post()
    if response.status_code == 401 and used == COREADI and coreadi.resync():
        response = post()
    response.raise_for_status()
    return response
