#!/usr/bin/env python3
# tools/pc-prep/devcheck (developers: needs this repository with its history, git and a JDK): runs the launcher's own pack checks on a pack made on the PC, compiled
# from the commit the APK was built from (its BuildConfig NX_COMMIT), with a BuildConfig made from the APK's own (every constant of its classes.dex; the Switch 1
# side's NX_PROFILES, which <clinit> joins, from its rows in the string pool). S1Judge / S2Judge say which checks they run.
# Usage: jvm_check.py <apk> <s1|s2> <pack dir> <game .nup or folder> <work dir> [<repo>]
import json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pc_tools

apk, side, pack, game, work = sys.argv[1:6]
repo = Path(sys.argv[6]) if len(sys.argv) > 6 else HERE.parents[2]
work = Path(work); work.mkdir(parents=True, exist_ok=True)
JAVA_HOME = None
for c in [shutil.which('javac')] + [str(p) for p in Path('C:/Program Files').glob('*/jdk-*/bin/javac.exe')]:
    if c and Path(c).is_file(): JAVA_HOME = Path(c).parent; break
if not JAVA_HOME: sys.exit('[RED] no JDK (javac) found')
git = shutil.which('git') or 'C:/Program Files/Git/cmd/git.exe'


def jstr(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '\\': out.append('\\\\')
        elif ch == '"': out.append('\\"')
        elif ch == '\n': out.append('\\n')
        elif ch == '\t': out.append('\\t')
        elif ch == '\r': out.append('\\r')
        elif o < 32 or o > 126: out.append('\\u%04x' % o)
        else: out.append(ch)
    return '"' + ''.join(out) + '"'


with zipfile.ZipFile(apk) as z:
    dexes = pc_tools.apk_dexes(z)
cls = pc_tools.SIDES[side][2]
bc = None
for d in dexes:
    bc = d.statics(cls, typed=True)
    if bc is not None: break
rows = []
if side == 's1':
    for d in dexes:
        for s in d.strings():
            if re.match(r'[0-9A-F]{16}\t', s) and '\n' not in s: rows.append(s)
commit = bc['NX_COMMIT'][1]
lines = ['package dev.nxnative.android;', 'public final class BuildConfig {']
TYPES = {'Ljava/lang/String;': 'String', 'Z': 'boolean', 'I': 'int', 'J': 'long'}
for name, (t, v) in bc.items():
    jt = TYPES.get(t)
    if not jt: continue
    if name == 'NX_PROFILES' and v is None and rows: v = '\n'.join(dict.fromkeys(rows))
    if name == 'NX_PROFILES' and v is not None: val = 'String.join("\\n", new String[] {' + ', '.join(jstr(r) for r in v.split('\n')) + '})'   # as build.gradle writes it (one constant is too long)
    elif jt == 'String': val = 'null' if v is None else jstr(v)
    elif jt == 'boolean': val = 'true' if v else 'false'
    else: val = str(v or 0) + ('L' if jt == 'long' else '')
    lines.append(f'    public static final {jt} {name} = {val};')
lines.append('}')
src = work / f'src-{commit}-{side}'
if not src.is_dir():
    path = 'android/app/src/main/java/dev/nxnative/android' if side == 's1' else 's2/android/app/src/main/java/dev/nxnative/android'
    tmp = work / f'{commit}-{side}.zip'
    subprocess.run([git, '-C', str(repo), 'archive', '--format=zip', '-o', str(tmp), commit, path], check=True)
    with zipfile.ZipFile(tmp) as z: z.extractall(work / f'x-{commit}-{side}')
    (work / f'x-{commit}-{side}' / path).rename(src); tmp.unlink()
bcdir = work / f'bc-{side}'; bcdir.mkdir(exist_ok=True)
(bcdir / 'BuildConfig.java').write_text('\n'.join(lines) + '\n', encoding='utf-8')
judge = HERE / ('S1Judge.java' if side == 's1' else 'S2Judge.java')
classes = ['Nup', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan', 'Verdict', 'GameList', 'Frontend',
           'PackFind', 'RewriteKey', 'KeyCache', 'Streams']
extra = [c.strip() for c in (work / f'extra-{side}.txt').read_text().split()] if (work / f'extra-{side}.txt').is_file() else []
files = [str(src / f'{c}.java') for c in classes + extra if (src / f'{c}.java').is_file()]
out = work / f'classes-{side}'; shutil.rmtree(out, ignore_errors=True)
tools_zip = work / f'tools-{side}.zip'
with zipfile.ZipFile(apk) as z, open(tools_zip, 'wb') as f: shutil.copyfileobj(z.open(pc_tools.SIDES[side][0] + 'tools.zip'), f)
for _ in range(12):   # the classes the checks need: those listed, then each one javac misses that the side's sources have (a class that needs Android stops it)
    r = subprocess.run([str(JAVA_HOME / 'javac'), '-nowarn', '-encoding', 'UTF-8', '-d', str(out)] + files + [str(judge), str(bcdir / 'BuildConfig.java')], capture_output=True, text=True)
    if not r.returncode: break
    miss = sorted({m for m in re.findall(r'symbol:\s+(?:class|variable) (\w+)', r.stdout + r.stderr) if (src / f'{m}.java').is_file() and str(src / f'{m}.java') not in files})
    if not miss: break
    files += [str(src / f'{m}.java') for m in miss]
if r.returncode: sys.exit('[RED] javac:\n' + r.stdout[-4000:] + r.stderr[-4000:])
r = subprocess.run([str(JAVA_HOME / 'java'), '-Xmx2g', '-cp', str(out), 'dev.nxnative.android.' + judge.stem, pack, game, str(tools_zip), str(work / f'keycache-{side}.tsv')])
sys.exit(r.returncode)
