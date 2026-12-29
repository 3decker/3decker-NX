#!/usr/bin/env python3
"""The generated licence text of the libraries an APK carries: Settings > About > Licenses > Other libraries (assets/licenses/other-libraries.txt).

It is made from what the build has, not from a list kept by hand: the Java and Kotlin libraries Gradle resolved, the native libraries it merged and the packages of the
packer's Python. components.tsv, beside this file, says whose each one is. A library with no row there stops the build: find its licence, add its text to
dm/peanuts/third_party/library-licenses/ when it is a new one, and add the row.

Usage: other_licenses.py --out <assets dir> --maven <file of group:artifact:version lines> --native <folder with *.so> [--python <a stage's python folder, or a python.zip>]...
           (android/app/build.gradle, nx<Variant>OtherLicenses)
       other_licenses.py --apk <file.apk>   checks a finished APK: every library and font has a row, and the text in it names every one of them. Changes nothing
"""
import argparse
import fnmatch
import io
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TABLE = HERE / 'components.tsv'
TEXTS = REPO / 'dm/peanuts/third_party/library-licenses'
KEPT = REPO / 'android/app/src/main/assets/licenses'   # the texts other rows of About show too ("@name")
KINDS = ('maven', 'native', 'python', 'inside', 'font')
FIELDS = ('kind', 'pattern', 'name', 'licence', 'texts', 'source', 'note')
NAME = 'licenses/other-libraries.txt'
INLINE = 7000          # a longer text is a file of its own in licenses/other/, so the page stays quick to open
MOST = 512 << 10       # LegalText.java reads no more than this of a text
RULE = '=' * 78
FONT_WITH = {'assets/resources/sharedFonts/': 'libCemuAndroid.so', 'assets/Sys/': 'libmain.so', 'assets/s2/': 'libnxhost_generic.so'}


class Missing(Exception):
    pass


def table(path=TABLE):
    rows = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#'): continue
        cells = line.split('\t')
        if len(cells) != len(FIELDS): raise Missing(f'{path.name}:{number}: {len(cells)} cells, not {len(FIELDS)}')
        if tuple(cells) == FIELDS: continue
        row = dict(zip(FIELDS, cells))
        if row['kind'] not in KINDS: raise Missing(f'{path.name}:{number}: no kind {row["kind"]!r}')
        if not (row['pattern'] and row['name'] and row['licence'] and row['source']): raise Missing(f'{path.name}:{number}: an empty cell')
        rows.append(row)
    return rows


def row_for(rows, kind, item):
    return next((r for r in rows if r['kind'] == kind and fnmatch.fnmatchcase(item, r['pattern'])), None)


def match(rows, kind, items):
    """→ [(item, row)]; Missing names every item without a row"""
    found = [(i, row_for(rows, kind, i)) for i in sorted(set(items))]
    bad = [i for i, r in found if r is None]
    if bad: raise Missing('\n'.join(f'{kind} library without a licence entry: {i}' for i in bad))
    return found


def maven_items(lines):
    """group:artifact → version, of "group:artifact:version" lines; the version lists (…-bom) are no code"""
    out = {}
    for line in lines:
        if not line.strip(): continue
        group, artifact, version = line.strip().split(':')
        if not artifact.endswith('-bom'): out[f'{group}:{artifact}'] = version
    return out


def python_items(names):
    """the packages in site-packages, of paths with / between folders"""
    out = set()
    for n in names:
        m = re.search(r'(?:^|/)site-packages/([^/]+)(/?)', n)
        if m and (m[2] or m[1].endswith(('.py', '.so'))) and not m[1].endswith(('.dist-info', '__pycache__')): out.add(m[1].split('.')[0])
    return out


def files_of(path):
    if path.is_dir(): return [p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file()]
    with zipfile.ZipFile(path) as z: return z.namelist()


def text_file(key):
    """the file of a "texts" name; "@@path" is a text elsewhere in the APK, which has no file here"""
    if key == '@GPL-3.0.txt': return REPO / 'LICENSE'
    return KEPT / key[1:] if key.startswith('@') else TEXTS / f'{key}.txt'


def where(key):
    if key.startswith('@@'): return f'assets/{key[2:]}'
    if key.startswith('@'): return key[1:]
    return f'other/{key}.txt' if text_file(key).stat().st_size > INLINE else f'"{key}" below'


def entry(title, row):
    lines = [title, f'    Licence: {row["licence"]}']
    if row['texts']: lines.append('    Text: ' + ', '.join(where(k) for k in row['texts'].split()))
    lines.append(f'    Source: {row["source"]}')
    if row['note']: lines.append(f'    {row["note"]}')
    return '\n'.join(lines)


def group(found, version=None):
    """entries of one section: the items that share a row are listed under it"""
    by_row = {}
    for item, row in found: by_row.setdefault(id(row), (row, []))[1].append(f'{item} {version[item]}' if version else item)
    return [entry(row['name'], row) + '\n' + '\n'.join(f'      - {i}' for i in items) for row, items in sorted(by_row.values(), key=lambda v: v[0]['name'].lower())]


def font_here(pattern, libs):
    """whether a font's part of the app is in this APK: the fonts come with an emulator's library or with the Switch 2 side"""
    lib = next((lib for start, lib in FONT_WITH.items() if pattern.startswith(start)), None)
    return lib is None or lib in libs


def compose(rows, maven, native, python):
    """→ (the page, {key: bytes} of the long texts beside it)"""
    found = [match(rows, k, i) for k, i in (('maven', maven), ('native', native), ('python', python))]
    libs = set(native)
    # `inside` rows go by the native file they are in: an APK without that file (Mali has no Switch 2 side) does not name them
    inside = [r for r in rows if r['kind'] == 'inside' and r['pattern'] in libs]
    font_rows = [r for r in rows if r['kind'] == 'font' and font_here(r['pattern'], libs)]
    used = [r for part in found for _, r in part] + inside + font_rows
    keys = sorted({k for r in used for k in r['texts'].split() if not k.startswith('@@')})
    gone = [k for k in keys if not text_file(k).is_file()]
    if gone: raise Missing('\n'.join(f'no licence text {text_file(k)}' for k in gone))
    own = [k for k in keys if not k.startswith('@')]
    long = {k: text_file(k).read_bytes() for k in own if text_file(k).stat().st_size > INLINE}
    out = ['Other libraries in this app',
           'Made by the build from the libraries it put in this APK. The app\'s own licence and the main projects it is built on are the other rows of About, Licenses.\n'
           'A text named here with no "below" is in About, Licenses, All license texts.']
    def part(title, entries):
        if entries: out.append(f'{RULE}\n{title}\n{RULE}'); out.extend(entries)
    part('1. Java and Kotlin libraries', group(found[0], maven))
    part('2. Native libraries (lib/arm64-v8a) and the packages of the packer\'s Python', group(found[1]) + group(found[2]))
    for lib in sorted({r['pattern'] for r in inside}):
        part(f'3. Libraries inside {lib} ({row_for(rows, "native", lib)["name"]})', [entry(r['name'], r) for r in inside if r['pattern'] == lib])
    part('4. Fonts', [entry(r['name'], r) + f'\n      - {r["pattern"]}' for r in font_rows])
    part('5. Licence texts', [f'--- {k} ---\n\n' + text_file(k).read_text(encoding='utf-8').strip('\n') for k in own if k not in long])
    return '\n\n'.join(out) + '\n', long


def write(out, page, long):
    data = page.encode()
    if len(data) > MOST: raise Missing(f'{NAME} is {len(data)} bytes; the app shows {MOST} at most (lower INLINE)')
    folder = Path(out) / 'licenses/other'
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir(): old.unlink()
    (Path(out) / NAME).write_bytes(data)
    for key, text in long.items(): (folder / f'{key}.txt').write_bytes(text)


def check_apk(path, rows):
    """→ what is wrong with a finished APK ([] when nothing)"""
    bad = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        native = {n.rsplit('/', 1)[1] for n in names if re.fullmatch(r'lib/[^/]+/[^/]+\.so', n)}
        fonts = {n for n in names if n.startswith('assets/') and (n.endswith(('.ttf', '.otf', '.ttc')) or re.search(r'/font_[^/]*\.bin$', n))}
        python = set()
        for n in names:
            if n.endswith('pack/python.zip'):
                with zipfile.ZipFile(io.BytesIO(z.read(n))) as p: python |= python_items(p.namelist())
        # AndroidX and a few others leave META-INF/<group>_<artifact>.version
        maven = {m[1].replace('_', ':', 1) for n in names if (m := re.fullmatch(r'META-INF/([a-z0-9.]+\.[a-z0-9.\-]+_[a-z0-9.\-]+)\.version', n))}
        page = z.read(f'assets/{NAME}').decode() if f'assets/{NAME}' in names else None
        for kind, items in (('native', native), ('font', fonts), ('python', python), ('maven', maven)):
            try: match(rows, kind, items)
            except Missing as e: bad += str(e).splitlines()
        if page is None: return bad + [f'the APK has no assets/{NAME}']
        lines = set(page.splitlines())
        bad += [f'{n} is in the APK but not in its {NAME}' for n in sorted(native | python) if f'      - {n}' not in lines]
        bad += [f'{n} is in the APK but not in its {NAME}' for n in sorted(maven) if f'\n      - {n} ' not in page]
        bad += [f'{NAME} names {t}, which the APK does not have' for t in sorted(set(re.findall(r'other/[\w.\-]+\.txt', page))) if f'assets/licenses/{t}' not in names]
    return bad


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--out'); a.add_argument('--maven'); a.add_argument('--native'); a.add_argument('--python', action='append', default=[]); a.add_argument('--apk')
    o = a.parse_args(argv)
    try:
        rows = table()
        if o.apk:
            bad = check_apk(o.apk, rows)
            if bad: raise Missing('\n'.join(bad))
            print(f'{o.apk}: every library and font has its licence entry'); return 0
        if not (o.out and o.maven and o.native): a.error('--out, --maven and --native, or --apk')
        maven = maven_items(Path(o.maven).read_text(encoding='utf-8').splitlines())
        native = {p.name for p in Path(o.native).rglob('*.so')}
        python = set().union(*(python_items(files_of(Path(d))) for d in o.python))
        page, long = compose(rows, maven, native, python)
        write(o.out, page, long)
        print(f'{NAME}: {len(maven)} Java libraries, {len(native)} native ones, {len(python)} Python packages, {len(page.encode())} bytes')
        return 0
    except Missing as e:
        sys.exit('\n'.join(f'[RED] {line}' for line in str(e).splitlines()) + f'\n[RED] android/licenses/components.tsv has the entries (how to add one: {Path(__file__).name})')


if __name__ == '__main__':
    sys.exit(main())
