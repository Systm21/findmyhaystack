#!/usr/bin/env python3

import base64
import json
import logging
import os
import ssl
import sys
import time
from collections import OrderedDict
from datetime import datetime,  timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import requests

import mh_config
import google_service
from register import apple_cryptography, pypush_gsa_icloud

google_service.prepare_environment(mh_config.getGoogleSecretsFile(), headless=True)
google = google_service.GoogleFindMyService(
    mh_config.getGoogleSecretsFile(),
    mh_config.getGoogleHistoryFile(),
    poll_minutes=mh_config.getGooglePollMinutes(),
    history_days=mh_config.getGoogleHistoryDays(),
    refresh_age_seconds=mh_config.getGoogleRefreshAgeSeconds(),
    locate_timeout=mh_config.getGoogleLocateTimeout())

logger = logging.getLogger()


class ServerHandler(BaseHTTPRequestHandler):

    def addCORSHeaders(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header("Access-Control-Allow-Headers", "X-Requested-With")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Headers", "Authorization")
        self.send_header("Access-Control-Allow-Private-Network","true")

    def authenticate(self):
        endpoint_user = mh_config.getEndpointUser()
        endpoint_pass = mh_config.getEndpointPass()
        if (endpoint_user is None or endpoint_user == "") and (endpoint_pass is None or endpoint_pass == ""):
            return True

        auth_header = self.headers.get('authorization')
        if auth_header:
            auth_type, auth_encoded = auth_header.split(None, 1)
            if auth_type.lower() == 'basic':
                auth_decoded = base64.b64decode(auth_encoded).decode('utf-8')
                username, password = auth_decoded.split(':', 1)
                if username == endpoint_user and password == endpoint_pass:
                    return True

        return False

    def do_OPTIONS(self):
        self.send_response(200, "ok")
        self.addCORSHeaders()
        self.end_headers()

    def sendJson(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.addCORSHeaders()
        self.send_header('Content-type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def readJsonBody(self):
        content_len = int(self.headers.get('content-length') or 0)
        if content_len == 0:
            return {}
        return json.loads(self.rfile.read(content_len))

    def handleGoogle(self, method, path):
        """Routes /google/* requests. Returns True if the request was handled."""
        try:
            if method == 'GET' and path == '/google/status':
                self.sendJson(200, dict(google.status(), appleEnabled=mh_config.isAppleEnabled()))
            elif method == 'GET' and path == '/google/devices':
                self.sendJson(200, {'devices': google.list_devices()})
            elif method == 'POST' and path == '/google/reports':
                body = self.readJsonBody()
                ids = [str(i) for i in body.get('ids', [])]
                results, errors = google.get_reports(ids, int(body.get('days', 7)), bool(body.get('refresh', True)))
                self.sendJson(200, {'results': results, 'errors': errors})
            elif method == 'POST' and path == '/google/register':
                body = self.readJsonBody()
                self.sendJson(200, google.register_custom_tracker(body.get('name'), bool(body.get('rolling', False))))
            else:
                self.sendJson(404, {'error': 'Unknown Google endpoint'})
        except google_service.GoogleNotConfigured as e:
            self.sendJson(409, {'error': str(e), 'configured': False})
        except Exception as e:
            logger.error(f'Google request {path} failed: {e}', exc_info=True)
            self.sendJson(502, {'error': str(e)})

    def do_GET(self):
        if not self.authenticate():
            self.send_response(401)
            self.addCORSHeaders()
            self.send_header('WWW-Authenticate', 'Basic realm="Auth Realm"')
            self.end_headers()
            return
        path = urlparse(self.path).path.rstrip('/')
        if path.startswith('/google'):
            self.handleGoogle('GET', path)
            return
        self.send_response(200)
        self.addCORSHeaders()
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"Nothing to see here")

    def do_POST(self):
        if not self.authenticate():
            self.send_response(401)
            self.addCORSHeaders()
            self.send_header('WWW-Authenticate', 'Basic realm="Auth Realm"')
            self.end_headers()
            return
        path = urlparse(self.path).path.rstrip('/')
        if path.startswith('/google'):
            self.handleGoogle('POST', path)
            return
        if not mh_config.isAppleEnabled():
            self.sendJson(409, {'error': 'Apple Find My is disabled on this endpoint'})
            return
        if hasattr(self.headers, 'getheader'):
            content_len = int(self.headers.getheader('content-length', 0))
        else:
            content_len = int(self.headers.get('content-length'))

        post_body = self.rfile.read(content_len)

        logger.debug('Getting with post: ' + str(post_body))
        body = json.loads(post_body)
        if "days" in body:
            days = body['days']
        else:
            days = 7
        logger.debug('Querying for ' + str(days) + ' days')
        unixEpoch = int(datetime.now().strftime('%s'))
        startdate = unixEpoch - (60 * 60 * 24 * days)

        datetime.fromtimestamp(startdate)

        # Date is always 1, because it has no effect
        data = {"search": [
            {"startDate": 1, "ids": list(body['ids'])}]}

        try:
            with requests.post("https://gateway.icloud.com/acsnservice/fetch",  auth=getAuth(regenerate=False, second_factor='sms'),
                              headers=pypush_gsa_icloud.generate_anisette_headers(),
                              json=data) as r:
                r.raise_for_status()

            logger.debug('Return from fetch service:')
            logger.debug(r.content.decode())
            result = json.loads(r.content.decode())
            results = result['results']

            newResults = OrderedDict()

            for idx, entry in enumerate(results):
                data = base64.b64decode(entry['payload'])
                timestamp = int.from_bytes(data[0:4], 'big') + 978307200
                if (timestamp > startdate):
                    newResults[timestamp] = entry

            sorted_map = OrderedDict(sorted(newResults.items(), reverse=True))

            result["results"] = list(sorted_map.values())
            self.send_response(200)
            # send response headers
            self.addCORSHeaders()
            self.end_headers()

            # send the body of the response
            responseBody = json.dumps(result)
            self.wfile.write(responseBody.encode())
        except requests.exceptions.ConnectTimeout:
            logger.error("Timeout to " + mh_config.getAnisetteServer() +
                         ", is your anisette running and accepting Connections?")
            self.send_response(504)
            self.addCORSHeaders()
            self.end_headers()
        except Exception as e:
            logger.error(f"Unknown error occurred {e}", exc_info=True)
            self.send_response(501)
            self.addCORSHeaders()
            self.end_headers()

    def getCurrentTimes(self):
        clientTime = datetime.now(timezone.utc).replace(microsecond=0).isoformat() + 'Z'
        clientTimestamp = int(datetime.now().strftime('%s'))
        return clientTime, time.tzname[1], clientTimestamp


def getAuth(regenerate=False, second_factor='sms'):
    if os.path.exists(mh_config.getConfigFile()) and not regenerate:
        with open(mh_config.getConfigFile(), "r") as f:
            j = json.load(f)
    else:
        mobileme = pypush_gsa_icloud.icloud_login_mobileme(username=mh_config.USER, password=mh_config.PASS)
        logger.debug('Mobileme result: ' + mobileme)
        j = {'dsid': mobileme['dsid'], 'searchPartyToken': mobileme['delegates']
             ['com.apple.mobileme']['service-data']['tokens']['searchPartyToken']}
        with open(mh_config.getConfigFile(), "w") as f:
            json.dump(j, f)
    return j['dsid'], j['searchPartyToken']



def check_if_anisette_is_reachable(max_retries=3, retry_delay=10):
    server_url = mh_config.getAnisetteServer()
    logging.info(f'Checking if Anisette {server_url} is reachable')
    for attempt in range(max_retries):
        try:
            response = requests.get(server_url, timeout=5)
            response.raise_for_status()
            return
        except (requests.RequestException, requests.HTTPError) as e:
            logger.error(f"Attempt {attempt + 1} failed: {str(e)}")
            if attempt < max_retries - 1:
                logger.error(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
    logger.error(f"Max retries reached. Program will exit. Make sure your Anisette is reachable and start again with 'docker start -ai macless-haystack'")
    sys.exit()

if __name__ == "__main__":
    if mh_config.isAppleEnabled():
        check_if_anisette_is_reachable()
        logging.info(f'Searching for token at ' + mh_config.getConfigFile())
        if not os.path.exists(mh_config.getConfigFile()):
            logging.info(f'No auth-token found.')
            apple_cryptography.registerDevice()
    else:
        logger.info('Apple Find My is disabled (apple_enabled = false)')

    if google.is_configured():
        logger.info('Google Find Hub is configured, polling every ' + str(mh_config.getGooglePollMinutes()) + ' minutes')
        google.start_poller()
    else:
        logger.info('Google Find Hub is not configured (no ' + mh_config.getGoogleSecretsFile() +
                    '). Run endpoint/google_setup.py to enable it.')

    Handler = ServerHandler

    httpd = ThreadingHTTPServer((mh_config.getBindingAddress(), mh_config.getPort()), Handler)
    httpd.timeout = 30
    address = mh_config.getBindingAddress() + ":" + str(mh_config.getPort())
    if os.path.isfile(mh_config.getCertFile()):
        logger.info("Certificate file " + mh_config.getCertFile() +
                    " exists, so using SSL")
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_context.load_cert_chain(certfile=mh_config.getCertFile(
        ), keyfile=mh_config.getKeyFile() if os.path.isfile(mh_config.getKeyFile()) else None)

        httpd.socket = ssl_context.wrap_socket(httpd.socket, server_side=True)

        logger.info("serving at " + address + " over HTTPS")
    else:
        logger.info("Certificate file " + mh_config.getCertFile() +
                    " not found, so not using SSL")
        logger.info("serving at " + address + " over HTTP")
    user = mh_config.getEndpointUser()
    passw = mh_config.getEndpointPass()
    if (user is None or user == "") and (passw is None or passw == ""):
        logger.warning("Endpoint is not protected by authentication")
    else:
        logger.info("Endpoint is protected by authentication")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        logger.info('Server stopped')
