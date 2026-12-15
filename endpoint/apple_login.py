#!/usr/bin/env python3
"""
Logs the endpoint in to Apple. Can run while the endpoint is running; no restart needed afterwards.

    docker exec -it findmyhaystack python endpoint/apple_login.py

--method coreadi (default)  Apple's own library, emulated. No Anisette server needed. Experimental.
--method anisette           the older way through an Anisette server. Apple has been refusing new
                            logins of this kind since about September 2026.
"""
import argparse
import getpass
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]

import mh_config  # noqa: E402
from register import apple_auth, coreadi  # noqa: E402


def _ask_yes(question):
    return input(f'{question} [Y/n] ').strip().lower() in ('', 'y', 'yes')


def _credentials():
    username = mh_config.getUser() or input('Apple ID: ').strip()
    password = mh_config.getPass() or getpass.getpass('Password: ')
    try:
        password.encode('utf-8')
    except UnicodeEncodeError:
        raise coreadi.CoreAdiError('The terminal does not send UTF-8. Start it with: docker exec -e LANG=C.UTF-8 -it …') from None
    return username, password


def _login_coreadi():
    if not coreadi.has_library():
        print(f"The login needs Apple's CoreADI library. It may not be shipped with the endpoint, but the endpoint\n"
              f"can download iTunes 12.8.3 from Apple ({coreadi.DOWNLOAD_MB} MB) and take it out of there. This is needed once.")
        if not _ask_yes('Download it now?'):
            raise coreadi.CoreAdiError(f'Put the library at {coreadi.library_path()} yourself, see FAQ.md')
        coreadi.install_library()
        print('The library is ready.')
    username, password = _credentials()
    print('Apple asks for a second factor: a code shown on your iPhone, iPad or Mac, or an SMS.')
    sms = input('Send the code to an Apple [d]evice or by [s]ms? [D/s] ').strip().lower() in ('s', 'sms')
    coreadi.login(username, password, sms)


def _login_anisette():
    from register import apple_cryptography
    apple_cryptography.registerDevice()


def run(method=None, replace=False):
    """Interactive login. Returns True if it succeeded."""
    if method is None:
        configured = mh_config.getAppleAuth()
        method = configured if configured != 'auto' else apple_auth.COREADI
    target = apple_auth.auth_file(method)
    if os.path.isfile(target) and not replace:
        print(f'There already is a login in {target}. Use --replace to log in again.')
        return False
    try:
        _login_coreadi() if method == apple_auth.COREADI else _login_anisette()
    except (KeyboardInterrupt, EOFError):
        print('\nCancelled.')
        return False
    except Exception as e:
        print(f'The login failed: {e}')
        return False
    print(f'Logged in to Apple, stored in {target}')
    if method == apple_auth.COREADI and os.path.isfile(mh_config.getConfigFile()):
        print('The endpoint uses this login from now on. Your Anisette login (auth.json) is unchanged; to go back to it,\n'
              'set apple_auth=anisette in config.ini and restart the endpoint.')
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--method', choices=[apple_auth.COREADI, apple_auth.ANISETTE])
    parser.add_argument('--replace', action='store_true', help='log in again although there already is a login')
    args = parser.parse_args()
    return 0 if run(args.method, args.replace) else 1


if __name__ == '__main__':
    sys.exit(main())
