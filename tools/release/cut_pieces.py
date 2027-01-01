#!/usr/bin/env python3
# 3DECKER-NX: new file
"""Cuts a finished full APK into a base and one split APK per console (android/app/pieces.tsv), for Pieces.java and PieceStore.java.

  cut_pieces.py --sizes APK                         what each piece weighs; writes nothing
  cut_pieces.py APK OUT --name 3decker-nx-2.1.8 --sdk ANDROID_SDK --ks KEYSTORE --alias ALIAS --pass-env VARIABLE [--only psp,3ds]

Every file is copied as it is stored, so a piece whose console did not change differs from the last release's only in its manifest and signature (a small update is then tiny).
Android asks that all pieces have the base's package, version code and signer. Their names end in .split, never .apk: an app from before them takes a release's first .apk as the
whole app (UpdateCheck.apk). The base lists the pieces with their sizes (MARK); OUT/pieces.tsv lists every file with its size and SHA-256. --only leaves the other consoles in the base."""
import argparse, fnmatch, hashlib, os, re, struct, subprocess, tempfile, zipfile
from pathlib import Path

TABLE = Path(__file__).resolve().parents[2] / 'android/app/pieces.tsv'
LIB = 'lib/arm64-v8a/'
MARK = 'assets/3decker-nx/base.txt'   # PieceStore.MARK
SPLIT = 'c_'   # PieceStore.SPLIT: Android's name for a piece cannot begin with a digit (3ds)
SIGNED = re.compile(r'META-INF/([^/]+\.(SF|RSA|DSA|EC)|MANIFEST\.MF)')


def table(text):
    r = {}
    for n, l in enumerate(text.splitlines(), 1):
        if not l or l.startswith('#'): continue
        c = l.split('\t')
        if len(c) != 3 or not re.fullmatch('[a-z0-9]{2,16}', c[0]) or c[0] == 'base' or c[0] in r: raise SystemExit(f'pieces.tsv line {n}: a key, a library and the files, each key once')
        pats = [p.strip() for p in c[2].split(',')]
        if not any(fnmatch.fnmatchcase(LIB + c[1], p) for p in pats if p[0] != '+'): raise SystemExit(f'pieces.tsv line {n}: {c[1]} is not among its files')
        r[c[0]] = (c[1], pats)
    return r


def assign(names, rows, only=None):
    """{key: [names]}, 'base' with the rest and with what a row marks +. A console whose library the APK lacks has no piece; a row's file that is not there, or is in two pieces, is an error"""
    have, out, taken, both = set(names), {'base': []}, {}, set()
    for k, (lib, pats) in rows.items():
        if LIB + lib not in have or only is not None and k not in only: continue
        out[k] = []
        for p in pats:
            got = [n for n in names if fnmatch.fnmatchcase(n, p.lstrip('+'))]
            if not got: raise SystemExit(f'{k}: the APK has no {p}')
            for n in got:
                if p[0] == '+': both.add(n)
                elif taken.setdefault(n, k) != k: raise SystemExit(f'{n} is in {taken[n]} and in {k}')
                if n not in out[k]: out[k].append(n)
    if only is not None and only - set(out): raise SystemExit('not in the APK: ' + ', '.join(sorted(only - set(out))))
    out['base'] = [n for n in names if (n not in taken or n in both) and not SIGNED.fullmatch(n)]
    return out


def needed(b):
    """DT_NEEDED of an ELF64 library"""
    ph, = struct.unpack_from('<Q', b, 32); n, = struct.unpack_from('<H', b, 56)
    seg = [struct.unpack_from('<IIQQQQQQ', b, ph + 56 * k) for k in range(n)]
    dyn = next((s for s in seg if s[0] == 2), None)
    if dyn is None: return []
    tags = [struct.unpack_from('<QQ', b, dyn[2] + i) for i in range(0, dyn[5], 16)]
    at = next(v for t, v in tags if t == 5); st = next(at - s[3] + s[2] for s in seg if s[0] == 1 and s[3] <= at < s[3] + s[5])
    return [b[st + v:b.index(b'\0', st + v)].decode() for t, v in tags if t == 1]


def dependencies(z, pieces):
    """A piece's library may need one of its own piece's or the base's only: the other consoles may not be there"""
    where = {}
    for k, l in pieces.items():
        for n in l:
            if n.startswith(LIB): where.setdefault(n[len(LIB):], set()).add(k)
    bad = [f'{n} ({k}) needs {d} ({", ".join(sorted(where[d]))})' for n, ks in where.items() for d in needed(z.read(LIB + n)) if d in where for k in ks if not where[d] & {k, 'base'}]
    if bad: raise SystemExit('a piece needs another:\n' + '\n'.join(bad))


def copy(src, out, infos, extra):
    """Writes a zip with the given entries of src byte for byte as stored, and extra {name: bytes} stored. Dates are fixed: the same content gives the same file"""
    cd, n = b'', 0
    with open(src, 'rb') as f, open(out, 'wb') as o:
        def put(name, method, crc, packed, size, body):
            nonlocal cd, n
            raw = name.encode(); at = o.tell()
            head = struct.pack('<HHHHHIII', 20, 0x800, method, 0, 0x21, crc, packed, size)
            o.write(b'PK\3\4' + head + struct.pack('<HH', len(raw), 0) + raw); body()
            cd += b'PK\1\2' + struct.pack('<H', 20) + head + struct.pack('<HHHHHII', len(raw), 0, 0, 0, 0, 0, at) + raw; n += 1
        for name, b in sorted(extra.items()): put(name, 0, zipfile.crc32(b), len(b), len(b), lambda: o.write(b))
        for i in infos:
            f.seek(i.header_offset); h = f.read(30)
            if h[:4] != b'PK\3\4': raise SystemExit(f'{i.filename}: no local header')
            a, e = struct.unpack_from('<HH', h, 26); f.seek(a + e, 1)
            def body(left=i.compress_size):
                while left:
                    b = f.read(min(left, 1 << 22))
                    if not b: raise SystemExit(f'{i.filename}: cut short')
                    o.write(b); left -= len(b)
            put(i.filename, i.compress_type, i.CRC, i.compress_size, i.file_size, body)
        at = o.tell(); o.write(cd + b'PK\5\6' + struct.pack('<HHHHIIH', 0, 0, n, n, len(cd), at, 0))


def manifest(facts, key):
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{facts['package']}" split="{SPLIT}{key}" android:versionCode="{facts['code']}" android:versionName="{facts['name']}" android:isFeatureSplit="true">
<uses-sdk android:minSdkVersion="{facts['min']}" android:targetSdkVersion="{facts['target']}" />
<application android:hasCode="false" android:extractNativeLibs="false" />
</manifest>'''


def tools(sdk):
    b = max((p for p in (sdk / 'build-tools').iterdir() if re.fullmatch(r'[\d.]+', p.name)), key=lambda p: [int(x) for x in p.name.split('.')])
    jar = max((sdk / 'platforms').glob('android-*/android.jar'), key=lambda p: [int(x) for x in re.findall(r'\d+', p.parent.name)])
    exe = '.exe' if os.name == 'nt' else ''
    return b / ('aapt2' + exe), b / ('zipalign' + exe), b / 'lib/apksigner.jar', jar


def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: raise SystemExit(f'{Path(str(a[0])).name} failed:\n{r.stdout[-2000:]}{r.stderr[-2000:]}')
    return r.stdout


def badging(aapt2, apk):
    t = run(aapt2, 'dump', 'badging', apk)
    def g(p): return re.search(p, t, re.M).group(1)
    return {'package': g(r"^package: name='([^']+)'"), 'code': g(r"versionCode='(\d+)'"), 'name': g(r"versionName='([^']*)'"), 'min': g(r"^(?:minSdkVersion|sdkVersion):'(\d+)'"), 'target': g(r"^targetSdkVersion:'(\d+)'")}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('apk', type=Path); p.add_argument('out', type=Path, nargs='?'); p.add_argument('--sizes', action='store_true'); p.add_argument('--name')
    p.add_argument('--sdk', type=Path); p.add_argument('--ks', type=Path); p.add_argument('--alias'); p.add_argument('--pass-env'); p.add_argument('--only', type=lambda s: set(s.split(',')))
    a = p.parse_args(argv)
    with zipfile.ZipFile(a.apk) as z:
        infos = {i.filename: i for i in z.infolist()}
        pieces = assign(list(infos), table(TABLE.read_text(encoding='utf-8')), a.only)
        if a.sizes:
            for k, l in pieces.items(): print(f'{k}\t{sum(infos[n].compress_size for n in l)}')
            return
        if not (a.out and a.name and a.sdk and a.ks and a.alias and a.pass_env): p.error('OUT, --name, --sdk, --ks, --alias and --pass-env are needed')
        if MARK in infos: raise SystemExit('this APK is a base already')
        dependencies(z, pieces)
    aapt2, zipalign, signer, jar = tools(a.sdk)
    facts = badging(aapt2, a.apk)
    a.out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(dir=a.out) as t:
        t = Path(t)
        for k, l in sorted(pieces.items(), key=lambda p: p[0] == 'base'):   # the base last: it lists the others with their sizes
            if k == 'base': extra = {MARK: ''.join(f'{r[0]}\t{r[2]}\n' for r in rows).encode()}
            else:
                (t / 'm.xml').write_text(manifest(facts, k), encoding='utf-8')
                run(aapt2, 'link', '--manifest', t / 'm.xml', '-I', jar, '-o', t / 'm.apk')
                with zipfile.ZipFile(t / 'm.apk') as m: extra = {'AndroidManifest.xml': m.read('AndroidManifest.xml')}
            out = a.out / f'{a.name}-{"" if k == "base" else "piece-"}{k}.split'
            copy(a.apk, t / 'raw.apk', [infos[n] for n in l], extra)
            run(zipalign, '-f', '-P', '16', '4', t / 'raw.apk', t / 'aligned.apk'); (t / 'raw.apk').unlink()
            run('java', '-jar', signer, 'sign', '--ks', a.ks, '--ks-key-alias', a.alias, '--ks-pass', 'env:' + a.pass_env, '--min-sdk-version', facts['min'], '--v1-signing-enabled', 'false', '--v2-signing-enabled', 'true',
                '--v3-signing-enabled', 'false', '--v4-signing-enabled', 'false', '--alignment-preserved', 'true', '--out', out, t / 'aligned.apk')
            (t / 'aligned.apk').unlink()
            h = hashlib.sha256()
            with open(out, 'rb') as f:
                for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
            rows.append((k, out.name, out.stat().st_size, h.hexdigest()))
            print(f'{k}\t{out.stat().st_size}', flush=True)
    (a.out / 'pieces.tsv').write_text(f'version\t{facts["code"]}\n' + ''.join('\t'.join(map(str, r)) + '\n' for r in rows), encoding='utf-8', newline='\n')


if __name__ == '__main__': main()
