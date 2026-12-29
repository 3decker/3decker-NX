#!/usr/bin/env python3
"""3decker-NX: checks that an APK does not tell who built it: no account name and no personal home folder in any of its files.

    check_apk_names.py <apk, aar or .so>...

Compilers write the path of a source file into what they build (__FILE__, assert, Rust's panics, OpenSSL's build line), and on a personal computer that
path starts with the home folder. This reads every file of the APK, the zips inside it too, its entry names and its signature block, as plain text and as
UTF-16, and exits 1 naming each file that holds:
  - the name of the account that runs this, as a whole word in any case (the project's own name may contain it). It is taken from the environment and
    never printed or kept here;
  - a home folder: C:\\Users\\<name>, /mnt/c/Users/<name>, /home/<name>, /Users/<name>. ALLOWED has the ones that are nobody's.
The cure: build with neutral paths (-ffile-prefix-map, --remap-path-prefix), or tools/release/neutral_paths.py on a library that is already built.
"""
import io
import os
import re
import sys
import zipfile
from pathlib import Path

# Build servers and examples in files other projects publish (python.org's Android Python, Ryujinx)
ALLOWED = {'runner', 'user', 'username', 'myuser', 'public', 'default', 'root', 'galahad'}
HOME = re.compile(rb'(?:[A-Za-z]:[\\/]+Users|(?<![\w.%-])(?:/mnt)?/[a-z]/Users|(?<![\w.%-])/(?:home|Users))[\\/]+([\w.~\x80-\xff-]+)')
UTF16 = re.compile(rb'(?:[\x20-\x7e]\0){4,}')
TEXT = re.compile(rb'[\x20-\x7e]')
MAX_DEPTH = 6


def account_names(env=None):
    """-> the building account's names, from the environment; ValueError when there is none (a check that knows no name would pass anything)"""
    env = os.environ if env is None else env
    names = {env.get(k, '') for k in ('USERNAME', 'USER', 'LOGNAME')}
    names |= {re.split(r'[\\/]', env.get(k, '').rstrip('\\/'))[-1] for k in ('USERPROFILE', 'HOME')}
    names = {n.lower() for n in names if n.strip()}
    if not names:
        raise ValueError('the environment does not say which account this is (USERNAME, USER, USERPROFILE, HOME)')
    return sorted(n for n in names if n not in ALLOWED and len(n) > 2)


def word(name):
    n = re.escape(name.encode('utf-8'))
    return re.compile(rb'(?<![0-9A-Za-z])' + n + rb'(?![0-9A-Za-z])', re.I)


def hits(data, words):
    """-> set of what a file's bytes hold: 'the account name', 'a home folder'"""
    out = set()
    for b in [data] + ([b'\n'.join(m[0].replace(b'\0', b'') for m in UTF16.finditer(data))] if b'\0' in data else []):
        for w, short in words:
            for m in w.finditer(b):
                # three or four letters turn up by chance in packed data: they count only inside a text
                if not short or len(TEXT.findall(b[max(0, m.start() - 8):m.end() + 8])) >= m.end() - m.start() + 12:
                    out.add('the account name')
                    break
        if any(m[1].decode('utf-8', 'replace').lower().rstrip('.') not in ALLOWED for m in HOME.finditer(b)):
            out.add('a home folder')
    return out


def tail(data, z):
    """-> what follows the last entry: an APK's signature block and the zip's directory"""
    last = max(z.infolist(), key=lambda i: i.header_offset, default=None)
    if last is None:
        return data
    h = last.header_offset
    return data[h + 30 + int.from_bytes(data[h + 26:h + 28], 'little') + int.from_bytes(data[h + 28:h + 30], 'little') + last.compress_size:]


def scan(data, where, words, depth=0):
    """-> [(file, what)] for a file and, when it is a zip, for all that is in it"""
    if data[:4] != b'PK\x03\x04':
        return [(where, w) for w in sorted(hits(data, words))]
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if depth >= MAX_DEPTH:
            raise zipfile.BadZipFile
    except zipfile.BadZipFile:
        return [(where, w) for w in sorted(hits(data, words))]
    found = [(where + ' (its directory or signature)', w) for w in sorted(hits(tail(data, z), words))]
    for i in z.infolist():
        if not i.is_dir():
            found += scan(z.read(i), where + '!' + i.filename, words, depth + 1)
    return found


def check(path, names):
    words = [(word(n), len(n) < 5) for n in names]
    return scan(Path(path).read_bytes(), Path(path).name, words)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    bad = 0
    try:
        names = account_names()
        for a in args:
            found = check(a, names)
            for f, what in found:
                print(f'  {f}: {what}', file=sys.stderr)
            if found:
                print(f'{Path(a).name}: {len(found)} place(s) that tell who built it (above)', file=sys.stderr)
                bad = 1
            else:
                print(f'{Path(a).name}: no account name, no home folder' + ('' if names else ' (this account has a common name: only folders were looked for)'))
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as e:
        print(f'check_apk_names: {e}', file=sys.stderr)
        return 1
    return bad


if __name__ == '__main__':
    sys.exit(main())
