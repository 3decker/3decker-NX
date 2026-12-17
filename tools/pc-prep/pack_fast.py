#!/usr/bin/env python3
# 3decker-NX PC prepare: the APK's own scripts/pack_android.py, unchanged (runpy), with its shader library build preceded by vk_shards.py (several translator processes at
# once into the same result folder) when the tools have no worker processes of their own. pack_android.py's own library build then finds every result current (same
# tools digest, inputs, validator and key) and only writes the library, so the library is the one a single process makes.
#   The Switch 1 tools (3decker-NX's engine) already run their shader build in worker processes on Windows (pack_android.py windows_shader_workers: DMSH_VK_WORKER,
#   DMSH_VK_WORKERS = -J): there the shards are left out ("auto"). The Switch 2 tools (Asterwake) translate in one process's threads, about 45 % of the CPU: shards.
#   A profile with a selected set (shader_seen.tsv) is left to the plain build (vk_shards.py splits the whole map only).
# Usage: pack_fast.py <tools dir> <shards|auto|0> <threads per shard> <pack_android.py arguments...>
import os, runpy, subprocess, sys
tools, shards, per = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(tools, 'scripts', 'pack_android.py')
own_pool = 'DMSH_VK_WORKER' in open(PACK, encoding='utf-8', errors='replace').read()
if shards == 'auto': shards = '0' if own_pool else '8'
run = subprocess.run
print(f'[parallel] shader translation: ' + (f'{shards} processes x {per} threads (vk_shards.py), then the tools\' own library write' if shards != '0'
      else 'the tools\' own worker processes (-J)' if own_pool else 'the tools\' own threads'), flush=True)


def run_(args, *a, **k):
    if shards != '0' and isinstance(args, (list, tuple)) and len(args) == 6 and str(args[1]).endswith(('vk_android_win.py', 'vk_android_build.py')) and args[2] == '--target':
        env = k.get('env') or os.environ
        r = run([sys.executable, '-u', os.path.join(HERE, 'vk_shards.py'), tools, env['DM_GAME'], str(args[4]), str(args[5]), shards, per], env=env)
        if r.returncode: print(f'[parallel] vk_shards.py exit code {r.returncode}: the plain build goes on from the results there are', flush=True)
    return run(args, *a, **k)


subprocess.run = run_
sys.argv = [PACK] + sys.argv[4:]
sys.path.insert(0, os.path.join(tools, 'scripts'))
runpy.run_path(PACK, run_name='__main__')
