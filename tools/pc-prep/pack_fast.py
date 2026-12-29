#!/usr/bin/env python3
# 3decker-NX PC prepare: the APK's own scripts/pack_android.py, unchanged (runpy), with its shader library build preceded by vk_shards.py (several translator processes at
# once into the same result folder) when the tools have no worker processes of their own. pack_android.py's own library build then finds every result current (same
# tools digest, inputs, validator and key) and only writes the library, so the library is the one a single process makes.
#   The Switch 1 tools (3decker-NX's engine) already run their shader build in worker processes on Windows (pack_android.py windows_shader_workers: DMSH_VK_WORKER,
#   DMSH_VK_WORKERS = -J): there the shards are left out ("auto"). The Switch 2 tools (Asterwake) translate in one process's threads, about 45 % of the CPU: shards.
#   A profile with a selected set (shader_seen.tsv) is left to the plain build (vk_shards.py splits the whole map only).
# Usage: pack_fast.py <tools dir> <shards|auto|0> <threads per shard> <pack_android.py arguments...>
import hashlib, os, re, runpy, shutil, subprocess, sys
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


def near(tools, env):
    """DM_GAMES_DIR (profiles outside the tools: a provisional or derived one, which may bring its own patches.tsv and patches.py) with each folder on the tools' own drive. The
    rewriter writes the path of every patch file from its own folder, and Windows has none between two drives ("path is on mount ..."). A folder on another drive is copied,
    its profiles only, to a place that is the same each time (that path is in the pack)"""
    drive = lambda p: os.path.splitdrive(os.path.abspath(p))[0].lower()
    base = env.get('NX_PC_PROFILES') or os.path.join(os.path.dirname(os.path.abspath(tools)), 'profiles')
    out = []
    for d in env.get('DM_GAMES_DIR', '').split(os.pathsep):
        if d and os.path.isdir(d) and drive(d) != drive(tools):
            to = os.path.join(base, hashlib.sha256(os.path.abspath(d).lower().encode()).hexdigest()[:12])
            shutil.rmtree(to, ignore_errors=True); os.makedirs(to, exist_ok=True)
            for n in sorted(os.listdir(d)):
                if re.fullmatch('[0-9A-Fa-f]{16}', n) and os.path.isfile(os.path.join(d, n, 'game.tsv')): shutil.copytree(os.path.join(d, n), os.path.join(to, n), dirs_exist_ok=True)
            print(f'[profiles] {d} is on another drive than the tools: read from {to}', flush=True); d = to
        if d: out.append(d)
    if out: env['DM_GAMES_DIR'] = os.pathsep.join(out)


near(tools, os.environ)
subprocess.run = run_
sys.argv = [PACK] + sys.argv[4:]
sys.path.insert(0, os.path.join(tools, 'scripts'))
runpy.run_path(PACK, run_name='__main__')
