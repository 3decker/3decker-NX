#!/usr/bin/env python3
# 3decker-NX PC prepare: the shader translation in several processes at once (one vk_android_build.py process holds one GIL: it used ~45 % of a PC's CPU).
# Runs the tools' vk_android_win.py (vk_android_build.py unchanged) on disjoint key lists into one shared result folder (DMSH_VK_RESULTS): pixel shaders first, then
# the rest (a vertex shader's padding reads its pixel shaders' results; build_keys adds them and finds them already built). Each shard writes a partial library into
# its own folder, thrown away. Afterwards pack_android.py's own full build finds every result current (same tools digest, inputs, validator, key) and only writes
# the library, so the library is the one a single process makes (Kirby NS2, 93,348 shaders: byte-identical).
# Usage: vk_shards.py <tools dir> <title ID> <package dir> <library cache dir> <shards> <threads per shard>
import os, subprocess, sys, tempfile, time
tools, game, pkg, cache, shards, per = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
gfx = os.path.join(tools, 'dm', 'gfx')
sys.path.insert(0, os.path.join(gfx, 'tools'))
os.environ['DM_GAME'] = game
src = open(os.path.join(gfx, 'nvn', 'dmsh_chain_vk.h'), encoding='utf-8').read()
V = src.split('#define DMSH_VK_CHAIN "', 1)[1].split('"', 1)[0]
import dmsh_chain
G = dmsh_chain.load_game()
loc = {}
for ln in open(G.table('shader_map.tsv'), encoding='utf-8'):
    c = ln.rstrip('\n').split('\t')
    if len(c) > 4 and c[0].endswith('.bin'): loc.setdefault(c[3], c[0])
sel = G.dir / 'shader_seen.tsv'
if sel.exists(): sys.exit(f'{sel} selects a set: the plain build runs (this script splits the whole map only)')
results = os.environ.get('DMSH_VK_RESULTS') or os.path.join(cache, 'v-' + V, 'results'); os.makedirs(results, exist_ok=True)
work = os.path.join(os.path.dirname(os.path.abspath(cache)), 'shard-work'); os.makedirs(work, exist_ok=True)
py = sys.executable
phases = [('pixel', sorted(k for k, f in loc.items() if f[:2] == 'ps')), ('other', sorted(k for k, f in loc.items() if f[:2] != 'ps'))]
done = set(n[:-2] for n in os.listdir(results) if n.endswith('.r'))
t00 = time.time()
for name, keys in phases:
    todo = [k for k in keys if k not in done]
    print(f'{name}: {len(todo):,} of {len(keys):,} shaders to build, {shards} processes x {per} threads', flush=True)
    if not todo: continue
    t0 = time.time(); procs = []
    for i in range(shards):
        part = todo[i::shards]
        if not part: continue
        d = tempfile.mkdtemp(prefix=f'{name}{i}-', dir=work)
        kf = os.path.join(d, 'keys.txt'); open(kf, 'w', newline='\n').write(''.join(k + '\n' for k in part))
        env = dict(os.environ, J=str(per), WORK=d, DMSH_VK_RESULTS=results, DMSH_VK_REQUIRE_ALL='0', PYTHONIOENCODING='utf-8')
        log = open(os.path.join(d, 'log.txt'), 'w', encoding='utf-8')
        procs.append((subprocess.Popen([py, os.path.join(gfx, 'tools', 'vk_android_win.py'), '--target', 'vulkan', pkg, os.path.join(d, 'out'), '@' + kf],
                                       env=env, stdout=log, stderr=subprocess.STDOUT), log, d))
    while any(p.poll() is None for p, _, _ in procs):
        time.sleep(15)
        n = sum(1 for x in os.listdir(results) if x.endswith('.r'))
        print(f'{name}: {n:,} results, {time.time() - t0:.0f} s', flush=True)
    bad = [(d, p.returncode) for p, _, d in procs if p.returncode]
    for p, log, d in procs: log.close()
    if bad: sys.exit(f'[RED] shard(s) failed: {bad} (see log.txt in each)')
    done = set(n[:-2] for n in os.listdir(results) if n.endswith('.r'))
    print(f'{name}: done in {time.time() - t0:.0f} s', flush=True)
print(f'all shards done in {time.time() - t00:.0f} s; pack_android.py now writes the library from the results', flush=True)
