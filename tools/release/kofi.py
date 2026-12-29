"""3DECKER-NX: the project's Ko-fi, in every place of this repository that shows it, from one line: docs/kofi.txt.

  python -I tools/release/kofi.py set <user>    writes docs/kofi.txt (the user is what follows ko-fi.com/ in the link) and the three places
  python -I tools/release/kofi.py set KOFI_USER takes it away from all of them
  python -I tools/release/kofi.py check         the three places say what docs/kofi.txt says (exit code 1 if not)

KOFI_USER means "not opened yet": then .github/FUNDING.yml names nobody (GitHub shows no Sponsor button), README.md has no block and the app has no row. The
places: .github/FUNDING.yml, README.md between its kofi marks, and Kofi.java (Settings > About). The website has its own line, kofi.js in the branch gh-pages.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE, FUNDING, README, JAVA = 'docs/kofi.txt', '.github/FUNDING.yml', 'README.md', 'android/app/src/main/java/dev/peanuts/ui/Kofi.java'
UNSET = 'KOFI_USER'
NAME = re.compile(r'[A-Za-z0-9_]{1,50}')
BEGIN, END = '<!-- kofi:begin -->', '<!-- kofi:end -->'


def block(user):
    if user == UNSET:
        return ''
    return f'''<p align="center">
  <a href="https://ko-fi.com/{user}"><img alt="Support 3decker-NX on Ko-fi" src="https://img.shields.io/badge/Support_3decker--NX-Ko--fi-5a6b7b?style=flat-square"></a><br>
  3decker-NX is free and complete for everyone. If you want to, you can help pay for test phones, the server and tools.<br>
  Donating is voluntary and gives nothing in return: no early versions, no priority, no games, no votes.<br>
  This is 3decker's Ko-fi. The one in the Peanuts Native part below is igawa6's. 3decker-NX is an independent project, not related to Nintendo.
</p>
'''


def funding(user):
    return '# Written by tools/release/kofi.py from docs/kofi.txt: do not edit. Without a user GitHub shows no Sponsor button\n' + (f'ko_fi: {user}\n' if user != UNSET else f'ko_fi: # {UNSET}\n')


def one(pattern, new, text, where):
    out, n = re.subn(pattern, lambda m: m[1] + new + m[2], text, flags=re.S)
    if n != 1:
        raise ValueError(f'{where}: {n} places for the Ko-fi, one expected')
    return out


def wanted(root, user):
    """{file: its text} for this user"""
    def read(f):
        return (root / f).read_bytes().decode('utf-8').replace('\r\n', '\n')
    return {FUNDING: funding(user),
            README: one(f'({re.escape(BEGIN)}\n).*?({re.escape(END)})', block(user), read(README), README),
            JAVA: one('(String USER = ")[^"]*(";)', user, read(JAVA), JAVA)}


def wrong(root):
    """What does not say the same as docs/kofi.txt"""
    user = (root / SOURCE).read_text(encoding='utf-8').strip()
    if not NAME.fullmatch(user):
        return [SOURCE]
    return [f for f, text in wanted(root, user).items() if not (root / f).is_file() or (root / f).read_bytes().decode('utf-8').replace('\r\n', '\n') != text]


def put(root, user):
    if not NAME.fullmatch(user):
        raise ValueError(f'"{user}" is not a Ko-fi user: give only what follows ko-fi.com/ (letters, numbers and _)')
    texts = wanted(root, user)   # all of them, before anything is written
    for f, text in {SOURCE: user + '\n', **texts}.items():
        (root / f).write_bytes(text.encode('utf-8'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('set', 'check'))
    ap.add_argument('user', nargs='?')
    a = ap.parse_args(argv)
    if (a.what == 'set') != bool(a.user):
        ap.error('set takes a user, check takes none')
    try:
        if a.what == 'set':
            put(ROOT, a.user)
        bad = wrong(ROOT)
    except (OSError, ValueError) as e:
        print(f'kofi: {e}', file=sys.stderr)
        return 1
    print('kofi: these do not say what docs/kofi.txt says, run "set": ' + ', '.join(bad) if bad else 'kofi: the same everywhere')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
