#!/usr/bin/env python3
# 3DECKER-NX: whether the generated Switch 2 module (android/s2lib/src/main, made by import_s2.py and not kept in git) still matches its source in s2/android/app:
# every Java file and every values/*.xml file is converted again (import_s2.convert_java / the values part of convert_res) and compared. A change made in
# s2/android/app and not in the generated tree (or the reverse) would otherwise ship a release without it (1.4.7 did, with DumpLayout's Switch 1 message).
# Usage: check_s2.py <repo root> [--sync]   (--sync writes the converted Java and values files into the generated tree; libraries and assets are left)
# Exit 0: same (or synced); 1: different; 2: no generated tree.
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_s2 as imp


def values_text(f, names):
    t = f.read_text(encoding='utf-8')
    t = re.sub(r'(<(?:%s)\b[^>]*\bname=")([^"]+)(")' % imp.VALUE_TAGS,
               lambda m: m.group(1) + imp.PREFIX + m.group(2) + m.group(3) if not m.group(0).startswith('<item') or 'type="' in m.group(0) else m.group(0), t)
    return imp.xml_refs(t, names)


def norm(t): return t.replace('\r\n', '\n')


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('.')
    sync = '--sync' in sys.argv
    app = root / 's2/android/app/src'
    gen = root / 'android/s2lib/src/main'
    if not (gen / 'AndroidManifest.xml').is_file():
        print('check_s2: no generated Switch 2 module (android/s2lib/src/main): nothing to check'); return 2
    res_srcs = [app / 'main/res', app / 'variant-play/res']
    names = {}
    for r in res_srcs:
        for k, v in imp.res_names(r).items(): names.setdefault(k, set()).update(v)
    names.setdefault('string', set()).add('app_name')
    bad = []
    jout = gen / 'java/dev/nxnative/android/s2'
    for src in (app / 'main/java/dev/nxnative/android', app / 'ondevice/java/dev/nxnative/android'):
        for f in sorted(src.rglob('*.java')):
            rel = f.relative_to(src)
            if rel.as_posix() == 'NxApp.java': continue
            want = imp.convert_java(f.read_text(encoding='utf-8'), names, f.name)
            dst = jout / rel
            have = dst.read_text(encoding='utf-8') if dst.is_file() else None
            if have is None or norm(have) != norm(want):
                bad.append(dst.relative_to(gen).as_posix())
                if sync: dst.parent.mkdir(parents=True, exist_ok=True); dst.write_text(want, encoding='utf-8')
    for src in res_srcs:
        for d in sorted(p for p in src.iterdir() if p.is_dir() and p.name.split('-')[0] == 'values'):
            for f in sorted(d.glob('*.xml')):
                want = values_text(f, names)
                dst = gen / 'res' / d.name / f.name
                have = dst.read_text(encoding='utf-8') if dst.is_file() else None
                if have is None or norm(have) != norm(want):
                    bad.append(dst.relative_to(gen).as_posix())
                    if sync: dst.parent.mkdir(parents=True, exist_ok=True); dst.write_text(want, encoding='utf-8')
    if not bad:
        print('check_s2: the generated Switch 2 module matches s2/android/app'); return 0
    print(('check_s2: synced %d file(s) from s2/android/app: ' if sync else 'check_s2: %d file(s) differ from s2/android/app: ') % len(bad) + ', '.join(bad[:12]) + (' …' if len(bad) > 12 else ''))
    return 0 if sync else 1


if __name__ == '__main__':
    sys.exit(main())
