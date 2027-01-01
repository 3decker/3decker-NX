#!/usr/bin/env python3
# 3DECKER-NX: new file
"""The small updates between a release's pieces (cut_pieces.py), made and checked as make_patches.py does for the whole APK:

  make_piece_patches.py --version 2.1.9 --full 3decker-nx-2.1.9.apk --pieces DIR [--before 2.1.8=DIR ...] [--bsdiff DIR]

To each piece of DIR (its pieces.tsv) from: the whole APK of the same version (a player who leaves it for pieces downloads almost nothing), the base of the same version (a new console
comes compressed), and the same piece of each earlier version. They go beside the pieces as update-piece-KEY-FROM-to-TO-HASH.patch, and their names into DIR/patches.txt. One that
is not worth it, or does not give the piece byte for byte, is left out: the app then downloads the whole piece."""
import argparse, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_patches as mp


def index(d): return {c[0]: (d / c[1], c[3]) for c in (l.split('\t') for l in (d / 'pieces.tsv').read_text(encoding='utf-8').splitlines()) if len(c) == 4}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--version', required=True); p.add_argument('--full', type=Path, required=True); p.add_argument('--pieces', type=Path, required=True)
    p.add_argument('--before', action='append', default=[]); p.add_argument('--bsdiff', type=Path)
    a = p.parse_args(argv)
    diff, new, good, bad = mp.load_bsdiff(a.bsdiff), index(a.pieces), [], 0
    before = [(v, index(Path(d))) for v, d in (b.split('=', 1) for b in a.before)]
    full = (a.full, mp.sha(a.full))
    with tempfile.TemporaryDirectory(prefix='patchtool_') as t:
        tool = mp.compile_tool(Path(t))
        for key, (piece, digest) in new.items():
            if mp.sha(piece) != digest: raise SystemExit(f'{piece.name} is not the one pieces.tsv lists')
            for v, (old, h) in [(a.version, full)] + ([(a.version, new['base'])] if key != 'base' else []) + [(v, i[key]) for v, i in before if key in i]:
                out = a.pieces / f'update-piece-{key}-{v}-to-{a.version}-{h[:16]}.patch'
                try:
                    mp.make_file(old, piece, out, diff, tool)
                    size, whole = out.stat().st_size, piece.stat().st_size
                    if size > whole * .9: out.unlink(); print(f'  not worth it  {out.name}: {size} of {whole}', flush=True); continue
                    good.append(out.name); print(f'  ok  {out.name}: {size} of {whole}', flush=True)
                except Exception as e: bad += 1; print(f'  missing  {out.name}: {type(e).__name__}: {e}', flush=True)
    (a.pieces / 'patches.txt').write_text(''.join(n + '\n' for n in good), encoding='utf-8', newline='\n')
    print(f'  {len(good)} small updates, {bad} missing')
    return 3 if bad else 0


if __name__ == '__main__': sys.exit(main())
