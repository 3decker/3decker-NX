#!/usr/bin/env python3
"""adb's stand-in for the tests (made an adb.exe by test_pc_app.py): a phone that is the folder NX_FAKE_PHONE, whose files are what was copied. It answers what
push-pack.py, prep.ps1 and steps.py ask, writes every command to <phone>/log.txt, and refuses what they never should ask (root, another folder, an install).
<phone>/state.json: devices (lines of `adb devices`), version, app (installed), free_kb, slow (seconds a MiB of a copy takes), opened (the app was started once, so its
files folder is there), cut and cut_pack (the .nup's copy, or the pack's, stops half way: lost = the cable, for good; back = the phone is there again; space; denied; odd),
fs (whom a copied file belongs to and what chmod does: shell = the shell user, chmod works, as on a Galaxy Z Fold 6; made_up = the storage says the app's own user and chmod
does nothing, as sdcardfs; stuck = the shell user and chmod does nothing; mute = stat says nothing), noname (mv refuses this many times), nodata (the shell may not look into Android/data), second (another phone is there once something was copied),
flick (a short cut of the connection, the phone is there again at once: perm = the chmod and the listing of the copy, chmod = only the chmod, swap = after the swap, swap_gone = the
same and the phone stays away, after = all from the first look at the old pack on), clean (what deletes main.bin from the copy: at the chmod, or late = between the last look and the swap). Owners and modes are in <phone>/modes.json;
a folder of the phone that has a file named .locked cannot be emptied by adb (the app's own files), but it can be renamed"""
import json, os, re, shlex, shutil, sys, time
from pathlib import Path

PHONE = Path(os.environ['NX_FAKE_PHONE'])
S = {'devices': ['PHONE1\tdevice'], 'version': '2.0.3', 'app': 'dev.threedecker.nx.test', 'free_kb': 90000000, 'slow': 0, 'opened': True, 'cut': '', 'cut_pack': '', 'fs': 'shell', 'noname': 0, 'nodata': False, 'second': False, 'flick': '', 'clean': ''}
if (PHONE / 'state.json').is_file(): S.update(json.loads((PHONE / 'state.json').read_text(encoding='utf-8')))
ALLOWED = ('/sdcard/3decker-NX/Games/Switch', f'/sdcard/Android/data/{S["app"]}/files/packs/', f'/sdcard/Android/data/{S["app"]}/files/s2/packs/')


APP_FILES = f'/sdcard/Android/data/{S["app"]}/files'
MODES = json.loads((PHONE / 'modes.json').read_text(encoding='utf-8')) if (PHONE / 'modes.json').is_file() else {}   # path -> [owner, mode]; not there: the app's own
SHELL, APP = '2000', '10411'
TITLE_END = tuple('0123456789ABCDEF')   # a pack's own name, not .partial or .replaced


def keep(): (PHONE / 'modes.json').write_text(json.dumps(MODES), encoding='utf-8')
def under(p, top): return p == top or p.startswith(top + '/')
def made(p, folder): MODES[p] = [APP, 'drwxrws---' if folder else '-rw-rw----'] if S['fs'] == 'made_up' else [SHELL, 'drwxrws---' if folder else '-rw-rw----']; keep()
def stop(why): print('fake adb: ' + why, file=sys.stderr); sys.exit(3)
def say(why): print(why, file=sys.stderr); sys.exit(1)
def there(p): return not (S['nodata'] and p.startswith('/sdcard/Android/data')) and _there(p)
def _there(p): return p == APP_FILES and S['opened'] or at(p, False).exists()


def at(p, write=True):
    if write and not (p + '/').startswith(ALLOWED): stop(f'REFUSED {p}')
    return PHONE / 'files' / p.replace(':', '_').lstrip('/')


def remove(p, name=''):
    """-> whether all of it went"""
    if not p.is_dir(): p.unlink(missing_ok=True); return True
    if (p / '.locked').is_file(): print(f'rm: {name}: Permission denied', file=sys.stderr); return False
    if not all([remove(f, f'{name}/{f.name}') for f in p.iterdir()]): return False
    p.rmdir(); return True


def paths(top, kind=None):
    """top and all in it, as the phone names them"""
    t = at(top, False)
    return [p for f in [t, *sorted(t.rglob('*'))] if kind is None or (kind == 'd') == f.is_dir() for p in [top + '/' + f.relative_to(t).as_posix() if f != t else top]] if t.exists() else []


def stat(p):
    if S['fs'] == 'mute': return print("stat: Unknown option 'c'", file=sys.stderr)
    owner, mode = MODES.get(p, [APP, 'drwxrws---' if p == APP_FILES or at(p, False).is_dir() else '-rw-rw----']); print(owner, mode, p)


def chmod(how, p):
    if S['fs'] != 'shell': return
    if how not in ('g+s,o+rwx', 'o+rw'): stop(f'REFUSED chmod {how}')
    if not under(p, ALLOWED[1][:-1]) and not under(p, ALLOWED[2][:-1]) and p != APP_FILES + '/s2': stop(f'REFUSED chmod of {p}')
    owner, m = MODES.get(p, [APP, ''])
    if owner != SHELL: print(f"chmod: '{p}': Operation not permitted", file=sys.stderr); sys.exit(1)
    MODES[p] = [owner, m[:-3] + ('rwx' if 'x' in how else 'rw-')]; keep()


def sh(c):   # one simple command -> whether it worked
    a = shlex.split(c)
    if a[:2] == ['pm', 'path']:
        if a[2] == S['app']: print(f'package:/data/app/{a[2]}/base.apk')
        return a[2] == S['app']
    if a[:2] == ['dumpsys', 'package']: print(f'    versionName={S["version"]}'); return True
    if a[0] == 'df': print('Filesystem 1K-blocks Used Available Use% Mounted on'); print(f'/dev/fuse 200000000 1 {S["free_kb"]} 1% /storage/emulated'); return True
    if a[0] == 'stat':
        p = at(a[3], False)
        if a[2] == '%u %A %n': stat(a[3]); return S['fs'] != 'mute'
        if p.is_file(): print(p.stat().st_size); return True
        print(f'stat: {a[3]}: No such file or directory', file=sys.stderr); return False
    if a[0] == 'mkdir':
        new = [p for p in (a[2].rsplit('/', n)[0] for n in range(a[2].count('/') - 1)) if not at(p, False).exists()]
        at(a[2], a[2] != APP_FILES + '/s2').mkdir(parents=True, exist_ok=True)
        for p in new:
            if under(p, APP_FILES) and p != APP_FILES: made(p, True)
        return True
    if a[0] == 'rm': return remove(at(a[2]), a[2])
    if a[0] == 'find' and a[2] == '-type' and a[4:6] == ['-exec', 'chmod']:
        for p in paths(a[1], a[3]): chmod(a[6], p)
        return True
    if a[0] == 'find' and a[2:] == ['-type', 'f']: print('\n'.join(paths(a[1], 'f'))); return True
    if a[0] == 'find' and a[2:7] == ['-type', 'f', '-exec', 'stat', '-c']:
        for p in paths(a[1], 'f'): print(at(p, False).stat().st_size, p) if S['fs'] != 'mute' else print("stat: Unknown option 'c'", file=sys.stderr)
        return True
    if a[0] == 'ls':
        if S['nodata']: print(f'ls: {a[1]}: Permission denied', file=sys.stderr)
        return not S['nodata']
    if a[0] == 'find' and a[2:4] == ['-exec', 'stat']:
        for p in paths(a[1]): stat(p)
        return True
    if a[0] == 'chmod': chmod(a[1], a[2]); return True
    if a[0] == 'mv':
        s, t = at(a[-2]), at(a[-1])
        if '-n' in a and t.exists(): return True
        n = PHONE / 'refused'; tries = int(n.read_text()) if n.is_file() else 0
        if tries < S['noname'] and a[-1].endswith(TITLE_END): n.write_text(str(tries + 1)); print(f"mv: bad '{a[-1]}': Operation not permitted", file=sys.stderr); return False
        if t.is_dir(): stop(f'REFUSED mv into the folder {a[-1]}')
        s.replace(t)
        for p in [p for p in MODES if under(p, a[-1])]: del MODES[p]
        for p in [p for p in MODES if under(p, a[-2])]: MODES[a[-1] + p[len(a[-2]):]] = MODES.pop(p)
        keep(); return True
    stop(f'REFUSED {c}')


def ended(c):
    """The command, and how it went, as phone.ps1 asks"""
    code = 0
    try: shell(c)
    except SystemExit as e:
        if e.code == 3: raise
        code = e.code
    print('nx-end', code or 0)


def flick(c):
    """The cut or the cleaner of state.json, at its command"""
    F, C, part = S['flick'], S['clean'], '.partial' in c
    if C == 'chmod' and part and '-type d' in c or C == 'late' and "' && mv '" in c: at(re.search(r"'([^']+\.partial)'", c)[1] + '/main.bin').unlink(missing_ok=True)
    if F in ('perm', 'chmod') and part and 'chmod' in c or F == 'perm' and "stat -c '%u" in c: say('error: closed')
    if F in ('swap', 'swap_gone') and "' && mv '" in c:
        try: shell(c)
        except SystemExit: pass
        if F == 'swap_gone': (PHONE / 'lost').touch()
        say('error: closed')
    if F == 'after' and '.replaced' in c and at(APP_FILES + '/packs', False).is_dir() and not list(at(APP_FILES + '/packs', False).glob('*.partial')): say('error: closed')


def shell(c):
    if m := re.fullmatch(r"if \[ -e '([^']+)' \]; then echo there; else echo none; fi", c): return print('there' if there(m[1]) else 'none')
    for part in c.split(' && '):
        if not sh(part): sys.exit(1)


def cut(how):
    if how == 'lost': (PHONE / 'lost').touch()
    say({'space': "adb: error: failed to copy 'x' to 'y': remote couldn't write file: No space left on device", 'denied': "adb: error: failed to copy 'x' to 'y': remote couldn't create file: Permission denied",
         'odd': 'adb: error: something else'}.get(how, "adb: error: failed to copy 'x' to 'y': couldn't read from device"))


def copy(s, t, how):
    t.parent.mkdir(parents=True, exist_ok=True)
    with open(s, 'rb') as f, open(t, 'wb') as g:
        while b := f.read(1 << 20):
            g.write(b); g.flush(); time.sleep(S['slow'])
            if how: cut(how)


a = sys.argv[1:]
with open(PHONE / 'log.txt', 'a', encoding='utf-8') as f: f.write(shlex.join(a) + '\n')
serial = a[1] if a[0] == '-s' else os.environ.get('ANDROID_SERIAL', '')
if a[0] == '-s': a = a[2:]
if S['second'] and (PHONE / 'files').is_dir():
    S['devices'] = [*S['devices'], 'PHONE2\tdevice']
    if not serial and a != ['devices']: say('error: more than one device/emulator')
if (PHONE / 'lost').is_file():
    if a == ['devices']: print('List of devices attached'); print(); sys.exit()
    say("error: device 'PHONE1' not found")
if a == ['get-state']: print(S['devices'][0].split('\t')[1])
elif a == ['devices']: print('List of devices attached'); print('\n'.join(S['devices'])); print()
elif a[0] == 'shell':
    c = ' '.join(a[1:])
    if c.endswith('; echo nx-end $?'): flick(c[:-16]); ended(c[:-16])
    else: flick(c); shell(c)
elif a[0] == 'push':
    s, t = Path(a[1]), at(a[2])
    if s.is_dir():
        if t.exists(): stop('REFUSED a push into a folder that is there')   # adb would put the pack a folder deeper
        made(a[2], True)
        for f in s.rglob('*'):
            made(f'{a[2]}/{f.relative_to(s).as_posix()}', f.is_dir())
            if f.is_file(): copy(f, t / f.relative_to(s), S['cut_pack'])
    else: copy(s, t, S['cut'])
    print(f'{a[1]}: 1 file pushed')
else: stop(f'REFUSED {a}')
