#!/usr/bin/env python3
"""adb's stand-in for the tests (made an adb.exe by test_pc_app.py): a phone that is the folder NX_FAKE_PHONE, whose files are what was copied. It answers what
push-pack.py, prep.ps1 and steps.py ask, writes every command to <phone>/log.txt, and refuses what they never should ask (root, another folder, an install).
<phone>/state.json: devices (lines of `adb devices`), version, app (installed), free_kb, slow (seconds a MiB of a copy takes), cut (a copy stops half way)"""
import json, os, re, shlex, shutil, sys, time
from pathlib import Path

PHONE = Path(os.environ['NX_FAKE_PHONE'])
S = {'devices': ['PHONE1\tdevice'], 'version': '2.0.3', 'app': 'dev.threedecker.nx.test', 'free_kb': 90000000, 'slow': 0, 'cut': False}
if (PHONE / 'state.json').is_file(): S.update(json.loads((PHONE / 'state.json').read_text(encoding='utf-8')))
ALLOWED = ('/sdcard/3decker-NX/Games/Switch', f'/sdcard/Android/data/{S["app"]}/files/packs/', f'/sdcard/Android/data/{S["app"]}/files/s2/packs/')


def stop(why): print('fake adb: ' + why, file=sys.stderr); sys.exit(1)


def at(p, write=True):
    if write and not (p + '/').startswith(ALLOWED): stop(f'REFUSED {p}')
    return PHONE / 'files' / p.replace(':', '_').lstrip('/')


def remove(p): shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)


def sh(c):   # one simple command -> whether it worked
    a = shlex.split(c)
    if a[:2] == ['pm', 'path']:
        if a[2] == S['app']: print(f'package:/data/app/{a[2]}/base.apk')
        return a[2] == S['app']
    if a[:2] == ['dumpsys', 'package']: print(f'    versionName={S["version"]}'); return True
    if a[0] == 'df': print('Filesystem 1K-blocks Used Available Use% Mounted on'); print(f'/dev/fuse 200000000 1 {S["free_kb"]} 1% /storage/emulated'); return True
    if a[0] == 'stat':
        p = at(a[3], False)
        if p.is_file(): print(p.stat().st_size); return True
        print(f'stat: {a[3]}: No such file or directory', file=sys.stderr); return False
    if a[0] == 'mkdir': at(a[2]).mkdir(parents=True, exist_ok=True); return True
    if a[0] == 'rm': remove(at(a[2])); return True
    if a[0] == 'mv':
        s, t = at(a[-2]), at(a[-1])
        if '-n' in a and t.exists(): return True
        s.replace(t); return True
    stop(f'REFUSED {c}')


def shell(c):
    if m := re.fullmatch(r"if \[ -d '([^']+)' \]; then (.*); fi && (.*)", c):
        if at(m[1]).is_dir(): shell(m[2])
        c = m[3]
    for part in c.split(' && '):
        if not sh(part): sys.exit(1)


def copy(s, t):
    t.parent.mkdir(parents=True, exist_ok=True)
    with open(s, 'rb') as f, open(t, 'wb') as g:
        while b := f.read(1 << 20):
            g.write(b); g.flush(); time.sleep(S['slow'])
            if S['cut']: stop('error: device offline')


a = sys.argv[1:]
with open(PHONE / 'log.txt', 'a', encoding='utf-8') as f: f.write(shlex.join(a) + '\n')
if a[0] == '-s': a = a[2:]
if a == ['devices']: print('List of devices attached'); print('\n'.join(S['devices'])); print()
elif a[0] == 'shell': shell(' '.join(a[1:]))
elif a[0] == 'push':
    s, t = Path(a[1]), at(a[2])
    if s.is_dir():
        for f in s.rglob('*'):
            if f.is_file(): copy(f, t / f.relative_to(s))
    else: copy(s, t)
    print(f'{a[1]}: 1 file pushed')
else: stop(f'REFUSED {a}')
