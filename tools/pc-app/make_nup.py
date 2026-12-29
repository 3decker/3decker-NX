#!/usr/bin/env python3
# 3decker-NX for Windows, the .nup step: peanuts/scripts/peanuts_build.py's own steps (probe the files, choose base + update + DLC, import, verify, icon) with the space
# checked first, and the finished .nup moved into its folder only when it is whole. Nothing here reads a key: the importer (dm/peanuts/import) does, on this PC.
#   make_nup.py --importer <nximport_cli.exe> --keys <prod.keys> --out <folder> <game files...>
# What the window reads: lines "@@<JSON>" ({"plan": ...}, {"done": <.nup>}, {"error": <code>, ...}); the rest is the log. The path of the keys file is not printed.
import argparse, importlib.util, json, os, shutil, sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MARGIN = 512 << 20


def load_builder():
    spec = importlib.util.spec_from_file_location('peanuts_build', REPO / 'peanuts' / 'scripts' / 'peanuts_build.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def tell(**k): print('@@' + json.dumps(k), flush=True)


class Stop(Exception):
    def __init__(self, code, **k): super().__init__(code); self.code, self.more = code, k


def free_name(folder, name):
    """<folder>/<name>, or with (2), (3)... when there is a file of that name: it may be the player's own, and is never replaced"""
    p, n = folder / name, 2
    while p.exists() or p.with_suffix('.png').exists():
        p = folder / f'{Path(name).stem} ({n}).nup'; n += 1
    return p


def step(code, what, *a):
    try: return what(*a)
    except SystemExit as e:
        if e.code not in (0, None): print(e.code, flush=True)
        raise Stop(code) from None


def make(pb, importer, keys, out, files):
    shown = pb.shown
    pb.shown = lambda cmd: shown(['<prod.keys>' if c == str(keys) else c for c in cmd])
    mode, _, files = step('files', pb.classify, files)
    if mode != 'nsp': raise Stop('files')
    titles = step('unreadable', pb.probe, importer, keys, files)
    bases = {t.app for t in titles if t.kind == 'base'}
    if not bases: raise Stop('no_base')
    if len(bases) > 1: raise Stop('several_games', names=', '.join(sorted({t.name or t.app for t in titles if t.kind == 'base'})))
    plan = step('files', pb.choose, titles, argparse.Namespace(update=None))
    used = [plan.base_file, *([plan.update_file] if plan.update_file else []), *plan.dlc_files]
    left = [str(f.name) for f in files if f not in used]
    size = sum(s + u for (f, _), (s, u, _c, app) in pb.SIZES.items() if f in used and app == plan.app)
    size = size or sum(f.stat().st_size for f in used)
    tell(plan={'title': plan.app, 'name': plan.name, 'version': plan.version or 0, 'update': bool(plan.update_file), 'dlc': len(plan.dlc_files), 'left_out': left, 'size': size})
    out.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(out).free
    if free < size + MARGIN: raise Stop('disk', need=size + MARGIN, free=free, where=str(out))
    # everything is written in a folder of its own: a stop at any point leaves no .nup outside it (the window removes it after a cancel)
    with tempfile.TemporaryDirectory(prefix='.3decker-partial-', dir=out, ignore_cleanup_errors=True) as tmp:
        tell(partial=tmp)
        nup = pb.nup_path(argparse.Namespace(nup=tmp), plan, files[0])
        step('import', pb.import_nup, importer, keys, nup, plan, False, True)
        pb.write_icon(importer, keys, nup, plan, False, True)
        final = free_name(out, nup.name)
        png = nup.with_suffix('.png')
        if png.is_file(): os.replace(png, final.with_suffix('.png'))
        os.rename(nup, final)
    tell(done=str(final))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--importer', type=Path, required=True); ap.add_argument('--keys', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True); ap.add_argument('files', nargs='+')
    a = ap.parse_args()
    try:
        if not a.importer.is_file(): raise Stop('no_importer')
        if not a.keys.is_file(): raise Stop('no_keys')
        make(load_builder(), a.importer, a.keys, a.out, a.files)
    except Stop as e:
        tell(error=e.code, **e.more); sys.exit(1)
    except OSError as e:
        print(f'[RED] {e}', flush=True); tell(error='disk_write' if e.errno in (13, 28, 30) else 'import'); sys.exit(1)


if __name__ == '__main__': main()
