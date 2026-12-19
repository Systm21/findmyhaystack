"""Small, side-effect-free HTTP Basic authentication check."""
import base64
import binascii
import hmac


def authenticate_header(header, username, password):
    # Preserve the explicitly unauthenticated configuration. A partial
    # configuration is not an invitation to accept an empty credential.
    if not username and not password:
        return True
    if not username or not password or not isinstance(header, str):
        return False

    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != 'basic':
        return False

    try:
        raw = base64.b64decode(parts[1], validate=True)
        supplied_user, supplied_password = raw.decode('utf-8').split(':', 1)
        # Compare UTF-8 bytes to handle non-ASCII credentials consistently.
        user_ok = hmac.compare_digest(supplied_user.encode('utf-8'), username.encode('utf-8'))
        pass_ok = hmac.compare_digest(supplied_password.encode('utf-8'), password.encode('utf-8'))
    except (ValueError, UnicodeError, binascii.Error):
        return False
    return user_ok and pass_ok
