"""Apple Find My key generation and the import file for the FindMyHaystack app."""
import base64
import hashlib
import random

from cryptography.hazmat.primitives.asymmetric import ec

APPLE_KEY_LENGTH = 28


def _b64(data):
    return base64.b64encode(data).decode('ascii')


def generate_apple_key():
    """
    One OpenHaystack key pair: {'private', 'public', 'hashed'} (Base64).
    'public' is the 28 byte advertisement key that goes onto the tag.
    """
    while True:
        private_key = ec.generate_private_key(ec.SECP224R1())
        private = private_key.private_numbers().private_value.to_bytes(APPLE_KEY_LENGTH, 'big')
        public = private_key.public_key().public_numbers().x.to_bytes(APPLE_KEY_LENGTH, 'big')
        hashed = _b64(hashlib.sha256(public).digest())
        # Same rule as generate_keys.py: the hashed key is used in file names, avoid '/' at the start
        if '/' not in hashed[:7]:
            return {'private': _b64(private), 'public': _b64(public), 'hashed': hashed}


def generate_apple_keys(count):
    return [generate_apple_key() for _ in range(count)]


def color_components(hex_color):
    hex_color = hex_color.lstrip('#')
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return [round(r, 4), round(g, 4), round(b, 4), 1]


def app_import_entry(tag):
    """One accessory in the JSON format the app imports (Settings > Import)."""
    apple_keys = (tag.get('apple') or {}).get('keys') or []
    google = tag.get('google') or {}
    entry = {
        'id': tag['appId'],
        'colorComponents': color_components(tag.get('color', '#0A84FF')),
        'name': tag['name'],
        'privateKey': apple_keys[0]['private'] if apple_keys else '',
        'icon': tag.get('icon', 'mappin'),
        'isActive': True,
        'additionalKeys': [k['private'] for k in apple_keys[1:]],
    }
    if google.get('id'):
        entry['googleId'] = google['id']
        entry['googleName'] = google.get('name') or tag['name']
    return entry


def new_app_id():
    return random.randrange(1, 10_000_000)
