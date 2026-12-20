# Blizzard's CASC storage as Diablo II: Resurrected ships it (casc.py: archives <chunk>-<archive>.data in data/, listed by text manifests, 8.4 GB in 1.0.34):
# jobs makes archive jobs of the current build's files, by archive, in ranges of about equal stored length; scan decodes each file of a range and scans it like a
# loose file (shader_split.py scan_blob: the game's shaders are SHAD containers, shad_shaders). Without it the split found only the 9 shaders of main and the
# game drew nothing.
# A reader of shader_split.py: shader_readers.py has the contract and the order.
# 3DECKER-NX: ported from seedds/nxnative f1cc3fddc (seedds, MIT; casc_jobs and casc_shaders of its shader_split.py), as a reader module of this tree.
import collections
import zlib

import casc

MAGICS = ()
JOB = 'CASC'   # an archive job of one CASC archive's files (jobs)


def jobs(ss, files, parts=64):
    """The CASC storages among files ((path, rel), ...): a folder with build_key.txt, a manifest (.psv) and its archives (.data) → ([(archive path, rel,
    (JOB, ((file ID, archive, offset, stored, decoded, encoding), ...))), ...], the archives taken: they hold nothing a loose scan reads). A storage whose
    manifests do not name the current build, or whose encoded keys do not match their lines, is named and its archives are scanned as loose files"""
    os = ss.os
    out, taken = [], set()
    for d in sorted({os.path.dirname(p) for p, _ in files if os.path.basename(p) == 'build_key.txt'}):
        if not casc.is_casc(d): continue
        rel_of = {p: r for p, r in files if os.path.dirname(p) == d}
        try: es = casc.files(d)
        except casc.Error as e: print(f'[RED] {d}: {e}; its archives are scanned as loose files', flush=True); continue
        by = collections.defaultdict(list)
        for e in es: by[os.path.join(d, e[1])].append(e)
        if lost := [a for a in by if a not in rel_of]: ss.red(f'{d}: the manifest names archive {os.path.basename(lost[0])}, which the RomFS lacks')
        step = sum(e[3] for e in es) / parts
        for a in sorted(by):
            cur, size = [], 0
            for e in sorted(by[a], key=lambda e: e[2]):
                cur.append(e); size += e[3]
                if size >= step: out.append((a, rel_of[a], (JOB, tuple(cur)))); cur, size = [], 0
            if cur: out.append((a, rel_of[a], (JOB, tuple(cur))))
        taken |= {p for p in rel_of if p.endswith('.data')}
    return out, taken


def casc_shaders(ss, path, rel, ents, out):
    """A range of one CASC archive's files (jobs), each decoded and scanned like a loose file. Labels: /<folder>/<file ID>"""
    with ss.open(path, 'rb') as f:
        for e in ents:
            label = f'/{ss.os.path.dirname(rel)}/{e[0]}'
            try: d = casc.read(f, e)
            except (casc.Error, zlib.error) as x: print(f'[RED] {label}: {x}; not scanned', flush=True); continue
            ss.scan_blob(d, label, out)


def scan(ss, path, rel, head, args, found, trees):
    casc_shaders(ss, path, rel, args[2][1], found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
