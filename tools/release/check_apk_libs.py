#!/usr/bin/env python3
"""3decker-NX: checks that a release APK carries every engine's native libraries (tools/release/expected_libs.tsv).

    check_apk_libs.py <apk> <flavor> [--expected <tsv>]

An engine is built into the APK only when its AAR (Dolphin, Cemu, Azahar) or generated module (Switch 2) is present, and
leaving it out is not a build error, so a release could ship without an engine. This exits 1, naming each engine and
library that is missing or empty, and 0 when all are there. It also warns, without failing, of each library that a phone
with 16 KB memory pages (some with Android 15 or later) could not load. Only lib/arm64-v8a/ is read: the APK is arm64-only.
"""
import argparse
import fnmatch
import struct
import sys
import zipfile
from pathlib import Path

ABI = 'lib/arm64-v8a/'
DEFAULT = Path(__file__).with_name('expected_libs.tsv')
NEW = Path(__file__).resolve().parents[2] / 'android/app/new_consoles.tsv'


def expected(tsv, flavor):
    """-> [(engine, pattern)] that apply to the flavor"""
    rows = []
    for n, line in enumerate(Path(tsv).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#') or line.startswith('engine\t'):
            continue
        cols = line.split('\t')
        if len(cols) != 3 or not all(c.strip() for c in cols):
            raise ValueError(f'{tsv}:{n}: expected 3 tab-separated columns: engine, flavors, library')
        engine, flavors, lib = (c.strip() for c in cols)
        if flavors == 'all' or flavor in [f.strip() for f in flavors.split(',')]:
            rows.append((engine, lib))
    return rows


def apk_libs(apk):
    """-> {library name: uncompressed size} under lib/arm64-v8a/"""
    with zipfile.ZipFile(apk) as z:
        return {i.filename[len(ABI):]: i.file_size for i in z.infolist()
                if i.filename.startswith(ABI) and '/' not in i.filename[len(ABI):]}


# Files the build makes with a tool that may be missing on the release machine, where Gradle only warns (build.gradle: python3 and fontTools):
# without the font, button icons in game text show as '?'
REQUIRED_ASSETS = ('assets/fonts/nintendo_ext.ttf',)
# The GPU driver an APK for older phones carries (android/app/bundled_drivers/<flavor>, ignored by git): Gradle packs whatever zip is there, so a
# worktree without it makes an APK without a driver and says nothing
BUNDLED_DRIVERS = {'legacy': 'assets/gpu_drivers/*.zip'}


def check_assets(apk, required=REQUIRED_ASSETS):
    """-> list of problems: each required asset missing or empty"""
    with zipfile.ZipFile(apk) as z:
        have = {i.filename: i.file_size for i in z.infolist()}
    return [f'asset {a} is missing' if a not in have else f'asset {a} is empty' for a in required if not have.get(a)]


def check_drivers(apk, flavor):
    """-> list of problems: the flavor's bundled GPU driver missing or empty"""
    pat = BUNDLED_DRIVERS.get(flavor)
    if not pat:
        return []
    with zipfile.ZipFile(apk) as z:
        hits = [i for i in z.infolist() if fnmatch.fnmatchcase(i.filename, pat)]
    if not hits:
        return [f'GPU driver: {pat} is missing (put the zip in android/app/bundled_drivers/{flavor})']
    return [f'GPU driver: {i.filename} is empty' for i in hits if not i.file_size]


def check(apk, flavor, tsv=DEFAULT):
    """-> list of problems (empty when the APK carries everything)"""
    libs = apk_libs(apk)
    problems = []
    for engine, pat in expected(tsv, flavor):
        hits = [n for n in libs if fnmatch.fnmatchcase(n, pat)]
        if not hits:
            problems.append(f'{engine}: {pat} is missing')
        else:
            problems += [f'{engine}: {n} is empty' for n in hits if libs[n] == 0]
    return problems


def check_new(apk, tsv=NEW):
    """-> list of problems: a console of android/app/new_consoles.tsv that is shown and not in the APK, or in it and not shown"""
    libs, problems = apk_libs(apk), []
    for line in Path(tsv).read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        key, shown, _, lib, _ = line.split('\t')
        if shown not in ('yes', 'no'):
            raise ValueError(f'{tsv}: {key}: yes or no, not {shown!r}')
        if shown == 'yes' and not libs.get(lib):
            problems.append(f'{key}: {lib} is missing or empty, and new_consoles.tsv shows the console')
        if shown == 'no' and lib in libs:
            problems.append(f'{key}: {lib} is there, and new_consoles.tsv keeps the console out')
    return problems


PAGE = 0x4000   # 16 KB


def elf_pages(head):
    """-> why a phone with 16 KB pages could not load the ELF file that starts with these bytes ('' when it can, or when they are no whole 64-bit header)"""
    if len(head) < 64 or head[:5] != b'\x7fELF\x02':
        return ''
    off, (size, n) = struct.unpack_from('<Q', head, 32)[0], struct.unpack_from('<HH', head, 54)
    if size < 56 or off + size * n > len(head):
        return 'its program headers were not read'
    segs = [struct.unpack_from('<IIQQQQQQ', head, off + i * size) for i in range(n)]   # type, flags, offset, vaddr, paddr, filesz, memsz, align
    load = [s for s in segs if s[0] == 1]
    if any(s[7] < PAGE or (s[2] - s[3]) % PAGE for s in load):
        return f'its segments are aligned to {min(s[7] for s in load) // 1024} KB (link it with -Wl,-z,max-page-size=16384)'
    for s in segs:
        if s[0] == 0x6474E552:   # PT_GNU_RELRO: the loader makes its whole pages read-only
            end = s[3] + s[6]
            if any(x[1] & 2 and x[3] < -(-end // PAGE) * PAGE and x[3] + x[6] > end for x in load):
                return 'its read-only data shares a 16 KB page with data that is written'
    return ''


def page_warnings(apk):
    """-> one line for each library under lib/arm64-v8a/ that a phone with 16 KB pages could not load"""
    out = []
    with zipfile.ZipFile(apk) as z:
        for i in z.infolist():
            if not i.filename.startswith(ABI) or not i.filename.endswith('.so'):
                continue
            with z.open(i) as f:
                why = elf_pages(f.read(65536))
            if not why and i.compress_type == zipfile.ZIP_STORED and i.file_size >= 64:   # loaded from inside the APK
                with open(apk, 'rb') as f:
                    f.seek(i.header_offset + 26)
                    name, extra = struct.unpack('<HH', f.read(4))
                if (i.header_offset + 30 + name + extra) % PAGE:
                    why = 'it is not at a 16 KB step of the APK (zipalign -P 16)'
            if why:
                out.append(f'{i.filename[len(ABI):]}: {why}')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('apk')
    ap.add_argument('flavor', choices=['standard', 'legacy', 'mali'])
    ap.add_argument('--expected', default=str(DEFAULT))
    a = ap.parse_args(argv)
    try:
        problems = check(a.apk, a.flavor, a.expected) + check_new(a.apk) + check_assets(a.apk) + check_drivers(a.apk, a.flavor)
        warnings = page_warnings(a.apk)
    except (OSError, zipfile.BadZipFile, ValueError) as e:
        print(f'check_apk_libs: {e}', file=sys.stderr)
        return 1
    name = Path(a.apk).name
    if warnings:
        print(f'WARNING: {name} ({a.flavor}): a phone with 16 KB memory pages could not load:')
        for w in warnings:
            print('  ' + w)
    if problems:
        print(f'{name} ({a.flavor}) does not carry what it must:', file=sys.stderr)
        for p in problems:
            print('  ' + p, file=sys.stderr)
        return 1
    engines = sorted({e for e, _ in expected(a.expected, a.flavor)})
    print(f'{name} ({a.flavor}): {len(apk_libs(a.apk))} libraries, every engine present ({", ".join(engines)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
