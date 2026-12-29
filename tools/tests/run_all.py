#!/usr/bin/env python3
"""Runs the Python tests of this repository, one process per file, and counts what passed, failed and was skipped.

  python tools/tests/run_all.py                   both sets, one after the other
  python tools/tests/run_all.py --set s2          the Switch 2 module's set only (s2/dm/tools/tests)
  python tools/tests/run_all.py --set main nsp    the main set, the files whose name contains "nsp"
  python tools/tests/run_all.py --jobs 6 --logs FOLDER --reasons

The two sets are two trees: the main one (dm/tools/tests, peanuts/tests, and the Python tests of dm/gfx, dm/host and tools/) runs in the repository's root, the Switch 2
module's in s2/, which has its own dm/, scripts/ and game profiles. A file run from the wrong folder, without DM_GAME or
without the tree on PYTHONPATH fails for that reason alone, so this script sets all three (DM_GAME only when --game or the
environment does not give one: DM_GAME counts for the main set, DM_GAME_S2 for the Switch 2 one).

A file passes when it ends with 0 and tests of it ran: one that ran none and does not say it was skipped counts as failed. A file
without unittest.main() is run by unittest itself. The counts of tests and the reasons of the skips come from unittest's own output (-v);
a file that raises SkipTest as it loads counts as a skipped file, with its reason. On Linux with dotnet, spirv-cross and
SPIRV-Tools the shader tests run the tree's own translator (translator, below). Every run writes the whole output of
each file to the logs folder. Ends with 1 when a file failed, 2 when no file matched."""
import argparse
import concurrent.futures
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SETS = {   # name: (tree, folders of tests, the game whose profile the tests read)
    'main': (REPO, ('dm/tools/tests', 'peanuts/tests', 'dm/gfx/tests', 'dm/host/tests', 'tools/compat', 'tools/history', 'tools/parity', 'tools/profiles', 'tools/release'), 'DM_GAME', '0100FF500E34A000'),
    's2': (REPO / 's2', ('dm/tools/tests', 'dm/gfx/tests', 'dm/host/tests', 'dm/ios/tests'), 'DM_GAME_S2', '0400000000010000'),
}
RAN = re.compile(r'^Ran (\d+) tests? in ', re.M)
RESULT = re.compile(r'^(?:OK|FAILED)(?: \((.*)\))?\s*$', re.M)
SKIP = re.compile(r"\.\.\. skipped (['\"])(.*)\1\s*$", re.M)
SKIP_FILE = re.compile(r'^(?:unittest\.case\.)?SkipTest: (.*)$', re.M)
SKIP_LINE = re.compile(r'^skip(?:ped)?: (.*)$', re.M | re.I)   # a plain script's own line


def command(path):
    """The file's command line: -v (the reasons of the skips) where the file hands its arguments to unittest"""
    text = path.read_text(encoding='utf-8', errors='replace')
    if re.search(r'^class \w+\(.*TestCase', text, re.M) and not re.search(r'unittest\.main\(|TextTestRunner', text):   # as a script it would run none of its tests and end with 0
        return [sys.executable, '-X', 'utf8', '-m', 'unittest', '-v', path.stem]
    return [sys.executable, '-X', 'utf8', str(path)] + (['-v'] if re.search(r'unittest\.main\(\s*\)', text) else [])


def read(code, out):
    """(outcome, tests run, tests skipped, reasons) of one file's exit code and output"""
    if code and not RAN.search(out):
        m = SKIP_FILE.findall(out)
        if m and out.rstrip().endswith(m[-1].rstrip()): return 'skipped', 0, 0, [m[-1].strip()]
    if code: return 'failed', sum(map(int, RAN.findall(out))), 0, []
    ran = sum(map(int, RAN.findall(out)))
    n = sum(int(x) for r in RESULT.findall(out) for x in re.findall(r'skipped=(\d+)', r))
    why = [m[1] for m in SKIP.findall(out)] or ([] if RAN.search(out) else [s.strip() for s in SKIP_LINE.findall(out)])
    if not ran and not n and not why: return 'failed', 0, 0, []   # it ended with 0 without a test
    return 'passed', ran, max(n, 0), why


def spirv_cross(tree):
    """The one the environment names, else the one tools/tests/spirv_cross.sh built, of the version the tree pins, else the system's; None without any"""
    if os.environ.get('SPIRV_CROSS'): return os.environ['SPIRV_CROSS']
    pin = tree / 'dm/gfx/tools/spirv_cross_bin/build.sh'
    tag = pin.is_file() and re.search(r'^TAG=(\S+)', pin.read_text(encoding='utf-8'), re.M)
    built = tag and Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / f'3decker-nx/spirv-cross-{tag[1]}/spirv-cross'
    return str(built) if built and built.is_file() else shutil.which('spirv-cross')


def translator(tree, tmp):
    """The shader tests' tools on Linux, where the environment names none: the translator of the tree (a .NET program, any system's) and the spirv-cross tools/tests/spirv_cross.sh built,
    of the version the tree pins, else the system's (the tree's is a Mac program).
    Only with both, or the tests would stop half way; without them they skip and say so"""
    if not sys.platform.startswith('linux'): return {}
    dll, dotnet, cross = tree / 'dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate.dll', shutil.which('dotnet'), spirv_cross(tree)
    if 'DMSH_TEST_XLATE' in os.environ: return {'SPIRV_CROSS': cross} if cross else {}   # a translator of one's own
    if not (dotnet and cross and dll.exists() and shutil.which('spirv-dis') and shutil.which('spirv-val')): return {}
    folder = tmp / f'translator-{tree.name}'
    run = folder / 'dmsh_xlate'
    if not run.exists():
        folder.mkdir(exist_ok=True)
        for f in dll.parent.glob('*.dll'):   # beside it, as in the tree: the tools compare them with the lock file
            try: (folder / f.name).symlink_to(f.resolve())
            except FileExistsError: pass   # another job's
        part = folder / f'part.{threading.get_ident()}'
        part.write_text(f'#!/bin/sh\nexec {shlex.quote(dotnet)} {shlex.quote(str(dll))} "$@"\n', encoding='utf-8'); part.chmod(0o755); part.replace(run)
    return {'DMSH_TEST_XLATE': str(run), 'SPIRV_CROSS': cross}


def one(name, path, args, logs, tmp):
    tree, _, var, game = SETS[name]
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1', PN_SKIP_LINT=os.environ.get('PN_SKIP_LINT', '1'),
               DM_GAME=args.game or os.environ.get(var) or game,
               PYTHONPATH=os.pathsep.join([str(path.parent), str(tree / 'dm/tools/tests'), str(tree)]), TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp), **translator(tree, tmp))
    t = time.monotonic()
    try:
        r = subprocess.run(command(path), cwd=tree, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=args.timeout)
        code, out = r.returncode, r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    except subprocess.TimeoutExpired as e:
        code, out = 124, (e.stdout or b'').decode('utf-8', 'replace') + f'\nstopped: more than {args.timeout} s\n'
    folder = path.parent.relative_to(tree).as_posix()
    log = logs / ('-'.join([name] + ([] if folder in ('dm/tools/tests', 'peanuts/tests') else folder.split('/')) + [path.stem]) + '.log')
    log.write_text(out, encoding='utf-8', newline='\n')
    return (name, path.relative_to(REPO).as_posix(), code, time.monotonic() - t, log, *read(code, out))


def how(r): return f'exit {r[2]}' if r[2] else 'it ran no tests'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*', help='run only the files whose name contains one of these')
    ap.add_argument('--set', choices=['main', 's2', 'all'], default='all')
    ap.add_argument('--jobs', type=int, default=max(1, min(3, (os.cpu_count() or 2) // 2)), help='files at once, of one set (default: 3; many start a compiler or a JVM, so more need more memory)')
    ap.add_argument('--game', help='the title ID the tests read the profile of, for the sets that run')
    ap.add_argument('--timeout', type=int, default=600, help='seconds a file may take')
    ap.add_argument('--logs', type=Path, help="folder for each file's output (default: a new temporary folder)")
    ap.add_argument('--reasons', action='store_true', help='every skipped test, not only the counts of each reason')
    args = ap.parse_args()
    logs = (args.logs or Path(tempfile.mkdtemp(prefix='run_all_'))).resolve()
    tmp = logs / 'tmp'; tmp.mkdir(parents=True, exist_ok=True)
    jobs = [(name, p) for name in SETS if args.set in (name, 'all') for d in SETS[name][1] for p in sorted((SETS[name][0] / d).glob('test_*.py'))
            if not args.names or any(n in p.stem for n in args.names)]
    if not jobs: print('no test file matches', file=sys.stderr); return 2
    print(f'{len(jobs)} files, {args.jobs} at once; logs: {logs}', flush=True)
    done = []
    for name in SETS:   # one set at a time: two at once can take all of a computer's memory
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            for f in concurrent.futures.as_completed([pool.submit(one, n, p, args, logs, tmp) for n, p in jobs if n == name]):
                done.append(f.result())
                if done[-1][5] == 'failed': print(f'FAILED {done[-1][1]} ({how(done[-1])}): {done[-1][4]}', flush=True)
    done.sort()
    bad = False
    for name in SETS:
        rows = [r for r in done if r[0] == name]
        if not rows: continue
        n = Counter(r[5] for r in rows); bad |= bool(n['failed'])
        print(f"\n{name}: {len(rows)} files: {n['passed']} passed, {n['failed']} failed, {n['skipped']} skipped; {sum(r[6] for r in rows)} tests run, {sum(r[7] for r in rows)} of them skipped")
        why = Counter()
        for r in rows:
            for w in r[8]: why[('file' if r[5] == 'skipped' else 'test', w)] += 1
        for (kind, w), c in sorted(why.items(), key=lambda x: (-x[1], x[0])): print(f'  skipped {c:4} {kind}{"s" if c > 1 else " "} {w}')
        if args.reasons:
            for r in rows:
                for w in r[8]: print(f'    {r[1]}: {w}')
        for r in rows:
            if r[5] == 'failed': print(f'  FAILED {r[1]} ({how(r)}, {r[3]:.0f} s): {r[4]}')
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
