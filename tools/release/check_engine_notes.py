#!/usr/bin/env python3
"""3decker-NX: refuses a release whose notes tell of a change in an engine library that the APK does not carry (tools/release/engine_patches.tsv).

    check_engine_notes.py check --version X.Y.Z [<apk>...]   the libraries in the APKs, or without one those of the AARs in this tree
    check_engine_notes.py record <engine>                    after its library was built with the patches: writes the build ID of the AAR in this tree

A row counts from the version whose folder in changes/ has one of its fragments (changes/next/ is the version without a date), and for every later one. The library passes when
its GNU build ID is the recorded one, and the patches are still those it was recorded with. Exits 1 and names what is wrong; to leave a library out, take its fragments out of
the version (and its lines out of the changelog and the notes file). `record` cannot see inside the library: run it only on one that was built with these patches.
"""
import argparse
import hashlib
import struct
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TSV = 'tools/release/engine_patches.tsv'
COLS = ['engine', 'aar', 'library', 'patches', 'fragments', 'without', 'build_id', 'patches_sha256']
ABI = 'arm64-v8a/'


def rows(repo=REPO):
    out = []
    for n, line in enumerate((repo / TSV).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#') or line == '\t'.join(COLS):
            continue
        c = line.split('\t')
        if len(c) != len(COLS) or not all(x.strip() for x in c):
            raise ValueError(f'{TSV}:{n}: expected {len(COLS)} tab-separated columns')
        out.append(dict(zip(COLS, c)))
    return out


def vkey(v):
    return tuple(int(x) for x in v.split('.'))


def versions_of(fragment, repo=REPO):
    """-> the versions whose notes have the fragment"""
    dates = [l.split('\t') for l in (repo / 'changes/versions.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
    nxt = next((v for v, d in reversed(dates) if d == '-'), None)   # the oldest: a later one's fragments wait in its own folder
    found = [p.parent.name for p in (repo / 'changes').glob(f'*/{fragment}.tsv')]
    return [v for v in (nxt if f == 'next' else f for f in found) if v]


def patches_sha(pattern, repo=REPO):
    files = sorted(repo.glob(pattern), key=lambda p: p.name)
    if not files:
        raise ValueError(f'no patch is {pattern}')
    h = hashlib.sha256()
    for p in files:
        d = p.read_bytes().replace(b'\r\n', b'\n')
        h.update(f'{p.name}\0{len(d)}\0'.encode() + d)
    return h.hexdigest()


def build_id(data):
    """-> the GNU build ID of a 64-bit little-endian ELF library, None without one"""
    if data[:6] != b'\x7fELF\x02\x01':
        raise ValueError('not a 64-bit ELF library')
    at, = struct.unpack_from('<Q', data, 40)
    size, count = struct.unpack_from('<HH', data, 58)
    for i in range(count):
        kind, _, _, off, length = struct.unpack_from('<IQQQQ', data, at + i * size + 4)
        end = off + length
        while kind == 7 and off + 12 <= end:   # SHT_NOTE
            name, desc, t = struct.unpack_from('<III', data, off)
            body = off + 12 + (name + 3 & ~3)
            if t == 3 and data[off + 12:off + 12 + name] == b'GNU\0':
                return data[body:body + desc].hex()
            off = body + (desc + 3 & ~3)
    return None


def library_id(archive, name):
    with zipfile.ZipFile(archive) as z:
        hit = [n for n in z.namelist() if n.endswith('/' + ABI + name)]
        if len(hit) != 1:
            raise ValueError(f'{Path(archive).name} has {len(hit)} files {ABI}{name}, not one')
        got = build_id(z.read(hit[0]))
    if not got:
        raise ValueError(f'{name} in {Path(archive).name} has no build ID')
    return got


def problems(version, apks=(), repo=REPO):
    out = []
    for r in rows(repo):
        notes = [f for f in r['fragments'].split() if any(vkey(v) <= vkey(version) for v in versions_of(f, repo))]
        if not notes:
            continue
        what = f"{r['engine']}: the notes {', '.join(notes)} need {r['library']} with {r['patches']}"
        if r['build_id'] == '-':
            out.append(f'{what}, and no library built with them is recorded (check_engine_notes.py record {r["engine"]})')
            continue
        if patches_sha(r['patches'], repo) != r['patches_sha256']:
            out.append(f'{what}, and the patches changed after it was recorded: build and record it again')
            continue
        for a in apks or [repo / r['aar']]:
            try:
                got = library_id(a, r['library'])
            except (OSError, ValueError, struct.error, zipfile.BadZipFile) as e:
                out.append(f'{what}: {e}')
                continue
            if got != r['build_id']:
                out.append(f"{what}; {Path(a).name} has {'the library from before them' if got == r['without'] else 'another library'} (build ID {got[:12]}, not {r['build_id'][:12]})")
    return out


def record(engine, repo=REPO):
    r = next((r for r in rows(repo) if r['engine'] == engine), None)
    if not r:
        raise ValueError(f'{TSV} has no engine {engine}')
    got = library_id(repo / r['aar'], r['library'])
    if got == r['without']:
        raise ValueError(f"{r['aar']} still has the library from before the patches: build it first")
    new = dict(r, build_id=got, patches_sha256=patches_sha(r['patches'], repo))
    text = (repo / TSV).read_text(encoding='utf-8')
    (repo / TSV).write_text(text.replace('\t'.join(r.values()), '\t'.join(new.values())), encoding='utf-8', newline='\n')
    return got


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    c = sub.add_parser('check'); c.add_argument('apks', nargs='*'); c.add_argument('--version', required=True)
    sub.add_parser('record').add_argument('engine')
    a = ap.parse_args(argv)
    try:
        if a.do == 'record':
            print(f'{a.engine}: build ID {record(a.engine)} recorded in {TSV}')
            return 0
        bad = problems(a.version, a.apks)
    except (OSError, ValueError, struct.error, zipfile.BadZipFile) as e:
        bad = [str(e)]
    for b in bad:
        print(f'FAIL: {b}')
    if not bad:
        print(f'the engine libraries carry what the notes of {a.version} tell')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
