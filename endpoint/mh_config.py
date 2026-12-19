import logging
import os
import configparser
import sys

sys.path.append(os.getcwd())

CONFIG_PATH = "data"
CONFIG_FILE = "auth.json"
CERT_FILE = "certificate.pem"  # optional
KEY_FILE = "privkey.pem"  # optional


def getConfigPath():
    script_path = os.path.abspath(__file__)
    return CONFIG_PATH if os.path.isabs(CONFIG_PATH) else os.path.dirname(script_path) + '/' + CONFIG_PATH


def load_config(path):
    """Missing config is optional; unreadable existing config must fail startup."""
    settings = configparser.ConfigParser()
    try:
        with open(path, 'r') as stream:
            settings.read_file(stream)
    except FileNotFoundError:
        if os.path.lexists(path):
            raise RuntimeError('config.ini cannot be read; refusing to use default settings') from None
    except (OSError, UnicodeError, configparser.Error):
        # Parsing errors can contain the actual configuration line, including
        # credentials. Do not copy that content into startup logs.
        raise RuntimeError('config.ini cannot be read; refusing to use default settings') from None
    return settings


config = load_config(getConfigPath() + '/config.ini')


def getAnisetteServer():
    return config.get('Settings', 'anisette_url', fallback='http://anisette:6969')


def getPort():
    return int(config.get('Settings', 'port', fallback='6176'))


def getBindingAddress():
    return config.get('Settings', 'binding_address', fallback='0.0.0.0')


def getUser():
    return config.get('Settings', 'appleid', fallback=None)


def getPass():
    return config.get('Settings', 'appleid_pass', fallback=None)


def getConfigFile():
    return getConfigPath() + '/' + CONFIG_FILE


def getCoreAdiAuthFile():
    return getConfigPath() + '/auth_adi.json'


def getAppleAuth():
    """auto, anisette or coreadi"""
    value = config.get('Settings', 'apple_auth', fallback='').strip().lower() or 'auto'
    if value not in ('auto', 'anisette', 'coreadi'):
        logging.warning(f'apple_auth={value} in config.ini is unknown, using auto')
        return 'auto'
    return value


def getCertFile():
    return getConfigPath() + '/' + config.get('Settings', 'cert', fallback=CERT_FILE)


def getKeyFile():
    return getConfigPath() + '/' + config.get('Settings', 'priv_key', fallback=KEY_FILE)


def getEndpointUser():
    return config.get('Settings', 'endpoint_user', fallback=None)


def getEndpointPass():
    return config.get('Settings', 'endpoint_pass', fallback=None)


def isAppleEnabled():
    return config.getboolean('Settings', 'apple_enabled', fallback=True)


def getGoogleSecretsFile():
    return getConfigPath() + '/' + config.get('Google', 'secrets_file', fallback='google_secrets.json')


def getGoogleHistoryFile():
    return getConfigPath() + '/' + config.get('Google', 'history_file', fallback='google_history.json')


def getGooglePollMinutes():
    return config.getint('Google', 'poll_interval_minutes', fallback=15)


def getGoogleHistoryDays():
    return config.getint('Google', 'history_days', fallback=30)


def getGoogleRefreshAgeSeconds():
    return config.getint('Google', 'refresh_age_seconds', fallback=300)


def getGoogleLocateTimeout():
    return config.getint('Google', 'locate_timeout_seconds', fallback=30)


def getLogLevel():
    logLevel = config.get('Settings', 'loglevel', fallback='INFO')
    return logging.getLevelName(logLevel)


logging.basicConfig(level=getLogLevel(),
                    format='%(asctime)s - %(levelname)s - %(message)s')
# Suppress http-log
logging.getLogger('urllib3').setLevel(logging.INFO)
