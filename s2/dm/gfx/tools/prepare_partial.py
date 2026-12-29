"""prepare_shaders.py for a game with no bundled profile whose shaders do not all translate: the library is written without those that fail.

The shaders step runs this only after prepare_shaders.py stopped on shaders that did not build (PackService leavesOut), with the same arguments. The kept results are used
and the failed shaders tried again. What still fails is listed in <cache>/v-<DMSH_VK_CHAIN>/failed.tsv (key, stage, status, error) beside the library: ShaderLibs.failed
counts its rows for the player and pack_android.py copies it. When none builds no library is kept, nor when more than
a few fail (too_many), unless the player accepted that (DM_SHADERS_ANYWAY=1).
After Asterwake's DMSH_VK_PARTIAL (5620caaa8, GPL-3.0), kept out of vk_android_build.py and prepare_shaders.py so that neither the library version nor the kept results change.
"""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dmsh_chain

FEW, SHARE = 5, 20   # PrepareText.java FEW_NOT_BUILT and NOT_BUILT_SHARE: the first try's stop is judged by the same numbers
LIBRARY, RECORD, STATUS = 'dmsh_vk.lib', 'failed.tsv', '_vk_build.json'


def stages(path):
    """key → stage of a shader_map.tsv"""
    with open(path, encoding='utf-8') as f:
        return {c[3]: c[2] for c in (l.rstrip('\n').split('\t') for l in f) if len(c) > 4 and c[0].endswith('.bin')}


def too_many(bad, total):
    """Whether bad of total shaders are more than a library may lack without asking the player: over half, or over FEW and over one in SHARE. A library without most of its game must not pass as finished"""
    return bad * 2 > total or bad > FEW and bad * SHARE > total


def record(folder, stage_of, anyway=False):
    """Lists the shaders the library in folder was written without → how many. Stops, and leaves no library, when none built, or too many did not and anyway is not set"""
    results = json.loads((folder / STATUS).read_text(encoding='utf-8'))
    bad = [r for r in results if r['st'] != 'ok']
    if bad and (len(bad) == len(results) or too_many(len(bad), len(results)) and not anyway):
        for name in (dmsh_chain.STAMP, LIBRARY): (folder / name).unlink(missing_ok=True)
        if len(bad) < len(results): sys.exit(f'[RED] {len(bad)} of {len(results)} shaders did not build: no library written (too many to go on without them)')
        sys.exit(f'[RED] none of {len(results)} shaders did build: no shader library was kept')
    out = folder / RECORD
    if not bad:
        out.unlink(missing_ok=True)
        return 0
    tmp = out.with_suffix('.partial')
    with tmp.open('w', encoding='utf-8', newline='\n') as f:
        for r in bad: f.write('\t'.join((r['key'], stage_of.get(r['key'], ''), r['st'], ' '.join((r['err'] or '').split())[:400])) + '\n')
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, out)
    print(f'[RED] {len(bad)} of {len(results)} shaders did not build: the library is written without them (listed in {RECORD})', flush=True)
    return len(bad)


def library_folder(cache):
    """The one library folder of this tree's version in the cache the build wrote to"""
    text = (HERE.parent / 'nvn/dmsh_chain_vk.h').read_text(encoding='utf-8')
    version = next(l.split('"')[1] for l in text.splitlines() if l.startswith('#define DMSH_VK_CHAIN '))
    return Path(cache) / f'v-{version}'


def main():
    import prepare_shaders
    folder = library_folder(sys.argv[6])   # <results cache> <apk> --target vulkan <package> <library cache>
    # an earlier run's: neither its status nor its list may speak for this library
    for name in (STATUS, RECORD): (folder / name).unlink(missing_ok=True)
    os.environ['DMSH_VK_REQUIRE_ALL'] = '0'
    prepare_shaders.main()
    record(folder, stages(prepare_shaders.split.GAME.table('shader_map.tsv')), os.environ.get('DM_SHADERS_ANYWAY') == '1')


if __name__ == '__main__':
    main()
