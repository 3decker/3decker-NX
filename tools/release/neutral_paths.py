#!/usr/bin/env python3
"""3decker-NX: takes the building account's home folder out of a library that is already built, without moving a byte of it.

    neutral_paths.py <in: .aar or .so> <out>

Each <drive>:/Users/<this account> (either slash) in a native library becomes a neutral /build/... of the SAME length: these are texts of messages
(__FILE__, asserts, a compiler's command line), so nothing else changes: not the code, not an address. In an AAR only the .so files are touched; every other
entry keeps its bytes, name, date and order. It then reads the result again and fails unless those are the only differences. check_apk_names.py is the check.
"""
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I leaves it out
import check_apk_names as names   # noqa: E402


def neutral(data, accounts):
    """-> (new bytes, how many places)"""
    count = 0

    def put(m):
        nonlocal count
        count += 1
        return (b'/build/' + b'machine' * (len(m[0]) // 7 + 1))[:len(m[0])]
    for a in accounts:
        data = re.sub(rb'[A-Za-z]:[\\/]Users[\\/]' + re.escape(a.encode('utf-8')) + rb'(?![0-9A-Za-z])', put, data, flags=re.I)
    return data, count


def verify(old, new, accounts):
    """ValueError unless `new` is `old` with only those texts changed"""
    want, _ = neutral(old, accounts)
    if len(old) != len(new) or want != new:
        raise ValueError('the result differs in more than the paths')


def convert(src, dst, accounts):
    """-> [(library, places)]"""
    src, dst = Path(src), Path(dst)
    if dst.exists():
        raise ValueError(f'{dst.name} is there already')
    done = []
    if not zipfile.is_zipfile(src):
        old = src.read_bytes()
        new, n = neutral(old, accounts)
        dst.write_bytes(new)
        verify(old, dst.read_bytes(), accounts)
        return [(src.name, n)]
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, 'w') as b:
        for i in a.infolist():
            data = a.read(i)
            if i.filename.endswith('.so'):
                data, n = neutral(data, accounts)
                if n:
                    done.append((i.filename, n))
            b.writestr(i, data, compress_type=i.compress_type)
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
        if [i.filename for i in a.infolist()] != [i.filename for i in b.infolist()]:
            raise ValueError('the entries differ')
        for i, j in zip(a.infolist(), b.infolist()):
            if i.filename.endswith('.so'):
                verify(a.read(i), b.read(j), accounts)
            elif a.read(i) != b.read(j):
                raise ValueError(f'{i.filename} differs')
    return done


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        done = convert(args[0], args[1], names.account_names())
    except (OSError, ValueError, zipfile.BadZipFile) as e:
        print(f'neutral_paths: {e}', file=sys.stderr)
        return 1
    for n, c in done:
        print(f'{n}: {c} path(s) made neutral')
    return 0


if __name__ == '__main__':
    sys.exit(main())
