#!/usr/bin/env python3
# 3DECKER-NX: the shaders a game asked for that its library lacks, saved while it ran (DM_NVN_SHDUMP, dm/gfx/nvn/nvn_shsave.h), translated into a library of their own, which the host searches
# after the game's (DM_VK_SHLIB_PLAYED, vka_shader.c). The game's own library is only read. The app runs it when the player says yes (dev.peanuts.build.PlayedShaders). To offer it in every game is
# an idea of Raitchi's (igawa6/Raitchi); no code of it is here.
#
# Usage: played_shaders.py <saved folder> <the game's library (dmsh_vk.lib), or - for none> <output folder>
#   The environment is mod_shaders.py's (DM_GAME, J, XLATE, SPIRV_VAL, ...). Each saved shader goes through shader_split.py's nvn_dumps, the reader Prepare uses: its stage, its lengths, and bytes
#   that give the key in its file name. Only those that neither the game's library nor an earlier run's has are translated, by vk_android_build.py with spirv-val; one that fails is left out.
#   Writes <output>/<n>/v-<DMSH_VK_CHAIN>/dmsh_vk.lib (n from 1; past LIBS of them everything saved goes into one again), then <output>/seen-<DMSH_VK_CHAIN>.tsv: each saved key and what became of it
#   (added, game, bad, failed), so nothing is offered twice. A run that fails or is stopped leaves the earlier libraries and the list as they were; exit 0 when it is done.
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mod_shaders as ms   # noqa: E402

LIBS = 4   # vka_shader.c VKA_PLAYED_LIBS


def split(saved, split_dir):
    """The saved shaders as a split's package and tables → {key: stage}"""
    os.environ['DM_SPLIT_SELECTED'] = '0'
    os.environ['PN_REUSE'] = '0'
    sys.path[:0] = [str(ms.TOOLS), str(ms.REPO / 'dm/tools')]
    import shader_split as S
    dumps = S.nvn_dumps(saved)
    if not dumps: return {}
    big, files = S.scan_jobs([])
    S.write_outputs(S.split_tables([], big, files, dumps, 1, None, {}, None), os.path.join(split_dir, 'pkg'), *(os.path.join(split_dir, n) for n in ms.TABLES))
    return ms.map_keys(os.path.join(split_dir, 'shader_map.tsv'))


def libraries(out, chain):
    """{number: library} of earlier runs at this version"""
    r = {int(d.name): d / ('v-' + chain) / ms.LIB for d in Path(out).iterdir() if d.name.isdigit()} if os.path.isdir(out) else {}
    return {n: p for n, p in sorted(r.items()) if p.is_file()}


def read_keys(path):
    """A library's keys; none when it cannot be read (the host refuses such a file too, and its shaders are made again)"""
    try: return ms.library_keys(str(path))
    except Exception as e: ms.say(f'[RED] played shaders: {path}: {e}'); return set()


def main(argv):
    if len(argv) != 3: raise SystemExit('usage: played_shaders.py <saved folder> <game library or -> <output folder>')
    saved, game_lib, out = argv[0], argv[1], Path(argv[2])
    sys.path.insert(0, str(ms.REPO / 'dm/games'))
    import game
    g, chain = game.load(), ms.chain_version()
    names = sorted(f[:-5] for f in os.listdir(saved) if f.endswith('.code'))
    out.mkdir(parents=True, exist_ok=True)
    work = Path(os.environ.get('PN_MOD_SHADERS_WORK') or tempfile.mkdtemp(prefix='played_', dir=os.environ.get('TMPDIR')))
    shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    fresh = out / 'new'   # on the library's own storage, so taking its place is a rename
    shutil.rmtree(fresh, ignore_errors=True)
    try:
        found, base, libs = split(saved, str(work / 'split')), ms.library_keys(game_lib), libraries(out, chain)
        have = {n: read_keys(p) for n, p in libs.items()}
        all_in_one = len(libs) >= LIBS
        new = sorted(k for k in found if k not in base and (all_in_one or not any(k in h for h in have.values())))
        really = [k for k in new if not any(k in h for h in have.values())]
        ms.say(f'played shaders: {len(names):,} saved, {len(found):,} whole, {len(really):,} to add')
        made = set()
        if really:
            prof = ms.profile_copy(g.dir, work / 'split', work / 'profile' / g.id)
            code = ms.run_build(['--target', 'vulkan', str(work / 'split/pkg'), str(fresh)] + new,
                                {'DM_GAME': str(prof), 'DMSH_VK_RESULTS': str(work / 'results'), 'DMSH_VK_DELTA_FROM': '', 'DMSH_VK_ABSENT_FILE': '', 'DMSH_VK_REQUIRE_ALL': ''})
            if code: return code
            lib = fresh / ('v-' + chain) / ms.LIB
            if not lib.is_file(): raise SystemExit(f'[RED] played shaders: the build wrote no {lib}')
            made = ms.library_keys(str(lib))
            if made:
                for d in fresh.iterdir():   # the library alone is kept
                    if d.name != lib.parent.name: shutil.rmtree(d, ignore_errors=True) if d.is_dir() else d.unlink()
                n = max([int(d.name) for d in out.iterdir() if d.name.isdigit()], default=0) + 1
                if all_in_one and not set().union(*have.values()) - base <= made: raise SystemExit('[RED] played shaders: the joined library lacks some of the earlier ones: they stay')
                os.replace(fresh, out / str(n))
                for d in list(out.iterdir()):   # what it takes the place of, and another version's
                    if d.name.isdigit() and int(d.name) != n and (all_in_one or not (d / ('v-' + chain) / ms.LIB).is_file()): shutil.rmtree(d, ignore_errors=True)
        had = set().union(made, *have.values())
        tmp = out / 'seen.tmp'
        tmp.write_text(''.join(f'{k}\t{"game" if k in base else "added" if k in had else "failed" if k in found else "bad"}\n' for k in names), encoding='utf-8', newline='')
        os.replace(tmp, out / f'seen-{chain}.tsv')
        ms.say(f'played shaders: {len(made & set(really)):,} added, {len(really) - len(made & set(really)):,} could not be translated')
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True); shutil.rmtree(fresh, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
