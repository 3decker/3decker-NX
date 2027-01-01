"""The small updates of a release: one patch from each earlier version's APK to the new one, per flavor, so that a player downloads only what changed.

  python -I tools/release/make_patches.py make OLD.apk NEW.apk OUT.patch [--bsdiff DIR]
  python -I tools/release/make_patches.py release --version X.Y.Z --cache DIR --out DIR APK...   [--last 1] [--bsdiff DIR]

`release` takes the last versions' APKs from GitHub (kept in --cache, each checked against GitHub's SHA-256), makes update-[flavor-]FROM-to-TO-HASH.patch for every APK given
and writes the names that are good into OUT/patches.txt. Each patch is applied with the app's own class (dev.peanuts.update.Patch, through the jvmtest's PatchTool)
and counts only when the result is the new APK byte for byte. What cannot be made is said and left out: a release never waits for a patch, the app then
downloads the whole APK. Exit code: 0 when all were made, 3 when some are missing.

The format (big endian; the app's reader is Patch.java): "3DNXPAT1", the old APK's size (8) and SHA-256 (32), the new one's, the three parts' lengths (8 each), then the
parts, each a zlib stream: the steps, the differences, the new bytes. A step is a byte and its numbers (7 bits a byte, low first): 0 end; 1 copy, from, length; 2 add
the differences to the old bytes, from, length; 3 new bytes, length.

bsdiff4 (BSD, https://pypi.org/project/bsdiff4/) makes the differences inside a changed library; it runs here only, nothing of it is in the app. --bsdiff names the folder it was
installed in (pip install --target DIR bsdiff4). Without it a changed file goes in whole: patches about twice as big, still right."""
import argparse
import hashlib
import importlib
import io
import json
import mmap
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAGIC = b'3DNXPAT1'
END, COPY, ADD, NEW = range(4)
NESTED_MIN = 100_000          # a stored .zip inside the APK above this is taken apart too (tools.zip: thousands of files, few change)
DIFF_MIN = 4_000
WORTH = 0.6                   # a patch above this part of the APK is not worth a second way
FIRST = (2, 1, 7, 0)           # the first version whose app takes small updates: from an older one they would serve nobody
FLAVORS = ('standard', 'legacy', 'mali')


class Window(io.RawIOBase):
    """bytes [at, at + size) of a mapped file as a file"""
    def __init__(self, m, at, size): self.m, self.at, self.size, self.p = m, at, size, 0
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.p
    def seek(self, o, w=0): self.p = o if w == 0 else self.p + o if w == 1 else self.size + o; return self.p
    def read(self, n=-1):
        n = self.size - self.p if n is None or n < 0 else max(0, min(n, self.size - self.p))
        b = self.m[self.at + self.p:self.at + self.p + n]; self.p += n
        return b


def entries(m, at, size, prefix=''):
    """(name, offset, stored length, method) of every file in the archive, and in the stored .zips in it"""
    for i in zipfile.ZipFile(Window(m, at, size)).infolist():
        o = at + i.header_offset
        name, extra = struct.unpack('<HH', m[o + 26:o + 30])
        o += 30 + name + extra
        if i.filename.endswith('.zip') and i.compress_type == 0 and i.compress_size > NESTED_MIN:
            yield from entries(m, o, i.compress_size, prefix + i.filename + '!')
        elif i.compress_size:
            yield prefix + i.filename, o, i.compress_size, i.compress_type


def number(n):
    b = bytearray()
    while n > 127: b.append(n & 127 | 128); n >>= 7
    b.append(n)
    return bytes(b)


def controls(raw):
    """bsdiff's (add, new, seek) triples; its numbers have a sign bit"""
    for at in range(0, len(raw), 24):
        yield tuple(v if v < 1 << 63 else (1 << 63) - v for v in struct.unpack_from('<QQQ', raw, at))


def load_bsdiff(folder):
    if folder:
        sys.path.insert(0, str(folder))
    try: return importlib.import_module('bsdiff4.core').diff
    except ImportError: return None


def make(old, new, diff=None):
    """The patch's bytes; old and new are bytes or maps"""
    steps, differences, fresh = bytearray(), [], []
    def put(what, n, at=None):
        if n: steps.extend(bytes([what]) + (b'' if at is None else number(at)) + number(n))
    def literal(b):
        put(NEW, len(b)); fresh.append(b)
    have, named = {}, {}
    for name, at, n, method in entries(old, 0, len(old)):
        have.setdefault(hashlib.sha256(old[at:at + n]).digest(), at); named[name] = (at, n, method)
    done = 0
    for name, at, n, method in sorted(entries(new, 0, len(new)), key=lambda e: e[1]):
        if at < done: raise ValueError(f'{name}: overlaps the file before it')
        literal(new[done:at])
        b, done = new[at:at + n], at + n
        same, was = have.get(hashlib.sha256(b).digest()), named.get(name)
        if same is not None: put(COPY, n, same)
        elif diff and was and method == 0 == was[2] and n > DIFF_MIN:
            raw, d, x = diff(old[was[0]:was[0] + was[1]], b)
            o = i = j = 0
            for add, more, seek in controls(raw):
                part = d[i:i + add]
                if part.count(0) == len(part): put(COPY, add, was[0] + o)
                else: put(ADD, add, was[0] + o); differences.append(part)
                literal(x[j:j + more])
                i += add; j += more; o += add + seek
        else: literal(b)
    literal(new[done:])
    steps.append(END)
    parts = [zlib.compress(b, 9) for b in (bytes(steps), b''.join(differences), b''.join(fresh))]
    head = MAGIC + b''.join(struct.pack('>Q', len(f)) + hashlib.sha256(f).digest() for f in (old, new)) + b''.join(struct.pack('>Q', len(p)) for p in parts)
    return head + b''.join(parts)


class Mapped:
    def __init__(self, path): self.path = path
    def __enter__(self):
        self.f = open(self.path, 'rb'); self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        return self.m
    def __exit__(self, *_): self.m.close(); self.f.close()


def sha(path):
    with open(path, 'rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


def compile_tool(to):
    src = ROOT / 'android/app/src'
    files = [src / f'main/java/dev/peanuts/update/{n}.java' for n in ('Patch', 'ApkDownload', 'Problem')] + [src / 'jvmtest/java/dev/peanuts/update/PatchTool.java']
    subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(to)] + [str(f) for f in files], check=True, capture_output=True, text=True)
    return to


def check(tool, old, patch, digest, size):
    """Applies the patch as the app does, with 64 MB of memory; raises when the result is not the APK"""
    r = subprocess.run(['java', '-Xmx64m', '-cp', str(tool), 'dev.peanuts.update.PatchTool', str(old), str(patch), digest, str(size)], capture_output=True, text=True)
    if r.returncode: raise ValueError(((r.stdout + r.stderr).strip().splitlines() or ['java failed'])[0])
    return r.stdout.strip()


def make_file(old, new, out, diff, tool):
    part = Path(str(out) + '.part')
    try:
        with Mapped(old) as a, Mapped(new) as b: part.write_bytes(make(a, b, diff))
        said = check(tool, old, part, sha(new), Path(new).stat().st_size)
        os.replace(part, out)
        return said
    finally: part.unlink(missing_ok=True)


def version(tag):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:-\d+)?', tag)
    return m and tuple(int(x or 0) for x in m.groups())


def apk_name(flavor, v): return f'3decker-nx-{v}.apk' if flavor == 'standard' else f'3decker-nx-{flavor}-{v}.apk'


def patch_name(flavor, old, new, digest): return f'update-{"" if flavor == "standard" else flavor + "-"}{old}-to-{new}-{digest[:16]}.patch'


def earlier(releases, new, last):
    """[(version text, {asset name: asset})] of the last published versions before new, the newest first"""
    found = {}
    for r in releases:
        v = version(r['tag_name'])
        if v and not r.get('draft') and FIRST <= v < version(new): found.setdefault(v, r)
    return [('.'.join(str(x) for x in (v if v[3] else v[:3])), {a['name']: a for a in found[v]['assets']}) for v in sorted(found, reverse=True)[:last]]


def fetch(asset, cache):
    want = (asset.get('digest') or '').removeprefix('sha256:')
    if not re.fullmatch('[0-9a-f]{64}', want): raise ValueError('GitHub gives no SHA-256 for it')
    to = cache / f'{want[:16]}-{asset["name"]}'
    if not (to.is_file() and to.stat().st_size == asset['size'] and sha(to) == want):
        part = Path(str(to) + '.part')
        try:
            with urllib.request.urlopen(asset['browser_download_url'], timeout=60) as r, open(part, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
            if sha(part) != want: raise ValueError('the download is not what GitHub lists')
            os.replace(part, to)
        finally: part.unlink(missing_ok=True)
    return to, want


def release(a, releases=None):
    for d in (a.out, a.cache): d.mkdir(parents=True, exist_ok=True)
    listed = a.out / 'patches.txt'
    listed.write_text('')
    missing, good, used = 0, [], set()
    diff = load_bsdiff(a.bsdiff)
    if not diff: print('  no bsdiff4 (--bsdiff): the patches will be about twice as big')
    if releases is None:
        r = subprocess.run(['gh', 'api', f'repos/{a.repo}/releases?per_page=60'], capture_output=True, text=True, encoding='utf-8', check=True)
        releases = json.loads(r.stdout)
    before = earlier(releases, a.version, a.last)
    if not before: print('  none: no earlier version whose app takes them (from 2.1.7 on)')
    with tempfile.TemporaryDirectory(prefix='patchtool_') as t:
        tool = compile_tool(Path(t))
        for flavor in FLAVORS:
            new = next((p for p in a.apks if p.name == apk_name(flavor, a.version)), None)
            if not new: continue
            for v, assets in before:
                name = apk_name(flavor, v)
                try:
                    if name not in assets: raise ValueError('that release has no such APK')
                    began = time.time()
                    old, digest = fetch(assets[name], a.cache)
                    used.add(old.name)
                    out = a.out / patch_name(flavor, v, a.version, digest)
                    if out.is_file():   # a dry run made it: checked again for the APK of today
                        try: said = check(tool, old, out, sha(new), new.stat().st_size)
                        except ValueError: out.unlink()
                    if not out.is_file(): said = make_file(old, new, out, diff, tool)
                    size, whole = out.stat().st_size, new.stat().st_size
                    if size > whole * WORTH: out.unlink(); raise ValueError(f'{size / 1e6:.0f} MB, not worth it')
                    good.append(out.name)
                    print(f'  ok  {out.name}: {size / 1e6:.1f} MB in place of {whole / 1e6:.0f}, {time.time() - began:.0f} s; {said}', flush=True)
                except Exception as e:   # whatever it is, the release goes on without this one
                    missing += 1
                    print(f'  missing  {name} to {a.version}: {type(e).__name__}: {e}', flush=True)
    listed.write_text(''.join(n + '\n' for n in good))
    if before and not missing:   # APKs no later release needs; only files this script named
        for f in a.cache.glob('*.apk'):
            if re.match('[0-9a-f]{16}-3decker-nx-', f.name) and f.name not in used: f.unlink()
    print(f'  {len(good)} small updates, {missing} missing')
    return 3 if missing else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='what', required=True)
    m = s.add_parser('make'); m.add_argument('old', type=Path); m.add_argument('new', type=Path); m.add_argument('out', type=Path); m.add_argument('--bsdiff', type=Path)
    r = s.add_parser('release'); r.add_argument('--version', required=True); r.add_argument('--repo', default='3decker/3decker-NX'); r.add_argument('--cache', type=Path, required=True)
    r.add_argument('--out', type=Path, required=True); r.add_argument('--last', type=int, default=1); r.add_argument('--bsdiff', type=Path); r.add_argument('apks', type=Path, nargs='+')
    a = p.parse_args(argv)
    if a.what == 'release': return release(a)
    with tempfile.TemporaryDirectory(prefix='patchtool_') as t: print(make_file(a.old, a.new, a.out, load_bsdiff(a.bsdiff), compile_tool(Path(t))), f'{a.out.stat().st_size} bytes')
    return 0


if __name__ == '__main__': sys.exit(main())
