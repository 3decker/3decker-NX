"""The host's tests as the phone runs them: `make arm64` in dm/host/tests. The host code only compiles for an arm64 Android phone (plat.h), so on a PC its tests do not build; this builds
all of `make run`'s for arm64 with arm64/cc, runs each under qemu's user mode, several at a time, and prints what passed. Results and each test's output go to build/arm64/results.
Needs a Linux with clang, lld, make, qemu-user, gcc-aarch64-linux-gnu and libc6-dev-arm64-cross. clang's arm64 sanitizer runtime cannot be installed beside the PC's own (the packages replace each
other, and every sanitizer build of the PC breaks), so that package and the arm64 libstdc++ are only unpacked, in build/arm64/tools (ARM64_ROOT: a folder that holds them already)."""
import argparse, glob, hashlib, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent   # --tests: the Switch 2 engine's (s2/dm/host/tests: make arm64 there)
B = 'build/arm64'
OUT = TESTS / B
# Tests that cannot run here, and why: (kind, reason). Not built
SKIP = {
    't_audio_device': ('Mac', "CoreAudio's device changes: the Mac output it tests left hle_audio.c (92a13af86)"),
    't_motion_apple': ('Mac', "Objective-C on GameController: a Mac's or an iPhone's controllers, no file of the app"),
    't_pad_apple': ('Mac', "as t_motion_apple"),
    't_motion_pro_mac': ('Mac', "as t_motion_apple, on IOKit"),
    't_haptics_apple': ('Mac', "as t_motion_apple, on CoreHaptics"),
    't_movie_avc': ('Mac', 'hle_movie_avc.c on VideoToolbox, which the app does not build; the phone\'s decoder is t_android_mavc'),
}
# Tests that run and fail for a reason outside the app
KNOWN = {
    't_android_guestmap': ('qemu', 'its /proc/self/maps shows 100 adjacent maps with the same flags as 101 lines where the kernel shows 2, and the test counts lines; it passes built for the PC'),
}

# Programs that need the phone's 39 bits of addresses (qemu hands out 47), as guest addresses travel in fields of that width. Not all: with -R qemu keeps the whole range reserved, so memory
# given back still looks mapped (t_android_unreserve), and a sanitizer's shadow memory does not fit beside it (t_svc_memory_16k stays at 47)
BITS39 = ('t_svc_memory', 't_svc_memory_unlimited', 't_svc_memory_stacks', 't_svc_memory_dirty', 't_sf')

# Tests whose own build looks for data races (ThreadSanitizer), which here are built with AddressSanitizer: what they check is checked, races are not
NO_RACES = {
    't_android_placesoon': "qemu's user mode gives no address space ThreadSanitizer supports; on a PC: clang -fsanitize=thread -I.. t_android_placesoon.c",
}


def tools():
    missing = [p for p, c in (('clang', 'clang'), ('lld', 'ld.lld'), ('make', 'make'), ('qemu-user', 'qemu-aarch64')) if not shutil.which(c)]
    if not glob.glob('/usr/lib/gcc-cross/aarch64-linux-gnu/*/libgcc.a'):
        missing.append('gcc-aarch64-linux-gnu')
    if not Path('/usr/aarch64-linux-gnu/lib/libc.so.6').exists():
        missing.append('libc6-dev-arm64-cross')
    if missing:
        sys.exit('make arm64 needs: ' + ' '.join(missing))
    root = Path(os.environ.get('ARM64_ROOT') or OUT / 'tools')
    rdir = Path(subprocess.run(['clang', '-print-resource-dir'], capture_output=True, text=True, check=True).stdout.strip()).resolve()
    v = rdir.name.split('.')[0]
    gcc = sorted(glob.glob('/usr/lib/gcc-cross/aarch64-linux-gnu/*'))[-1].rsplit('/', 1)[1]

    def rt():
        return next(iter(glob.glob(f'{root}/usr/lib/llvm-{v}/lib/clang/*/lib/linux/libclang_rt.asan-aarch64.a')), None)
    want = ([] if rt() else [f'libclang-rt-{v}-dev:arm64']) + ([] if (root / 'usr/aarch64-linux-gnu/include/c++').is_dir() else [f'libstdc++-{gcc}-dev-arm64-cross'])
    if '-lz' in (TESTS / 'Makefile').read_text() and not (root / 'usr/lib/aarch64-linux-gnu/libz.a').exists():
        want.append('zlib1g-dev:arm64')
    if want:
        deb = root / 'deb'
        deb.mkdir(parents=True, exist_ok=True)
        for p in want:   # unpacked only: nothing of the system changes
            if subprocess.run(['apt-get', 'download', p], cwd=deb).returncode:
                sys.exit(f'could not download {p}' + (' (dpkg --add-architecture arm64 and apt-get update make it known)' if p.endswith(':arm64') else ''))
        for d in deb.glob('*.deb'):
            subprocess.run(['dpkg', '-x', str(d), str(root)], check=True)
    if not rt():
        sys.exit(f'no arm64 sanitizer runtime for clang {v} in {root}')
    res = OUT / 'clang'   # clang's own headers with the arm64 runtime
    res.mkdir(parents=True, exist_ok=True)
    for n, t in (('include', rdir / 'include'), ('lib', Path(rt()).parents[1])):
        if (res / n).is_symlink():
            (res / n).unlink()
        (res / n).symlink_to(Path(t).resolve())
    return dict(os.environ, ARM64_ROOT=str(root.resolve()), ARM64_RT=str(res), ARM64_LIB=str(OUT / 'lib'))


def library(env, game):
    lib = OUT / 'lib'
    lib.mkdir(exist_ok=True)
    flags = '-O1 -g -w -ffunction-sections -fdata-sections -I..'.split() + [f'-I../gen/{game}', f'-I../../games/{game}']
    objs = []
    for src in (HERE / 'start.c', '../plat/plat_android.c', '../hle_bigstack.c', HERE / 'aaudio.c', HERE / 'unreached.c', HERE / 'qemu.c'):
        o = lib / (Path(src).stem + '.o')
        subprocess.run([str(HERE / 'cc'), *flags, '-c', str(src), '-o', str(o)], cwd=TESTS, env=env, check=True)
        if src != HERE / 'start.c':
            objs.append(str(o))
    a = lib / 'libplat.a'
    a.unlink(missing_ok=True)
    subprocess.run(['ar', 'rcs', str(a), *objs], check=True)


def wrap():
    """Each test's program becomes <name>.elf and <name> a script that runs it, so the Makefile's own command lines (arguments, environment, loops) run as they are"""
    for p in OUT.rglob('*'):
        if p.is_symlink() or not p.is_file() or p.suffix in ('.o', '.a', '.so', '.elf') or p.is_relative_to(OUT / 'tools') or p.is_relative_to(OUT / 'results'):
            continue
        with open(p, 'rb') as f:
            h = f.read(20)
        if h[:4] == b'\x7fELF' and h[18] == 183:   # EM_AARCH64
            space = '-R 0x8000000000 ' if p.name in BITS39 else ''
            p.rename(f'{p}.elf')
            p.write_text(f'#!/bin/sh\nexec qemu-aarch64 {space}-L /usr/aarch64-linux-gnu -0 "$0" "$0.elf" "$@"\n')
            p.chmod(0o755)


def scratch():
    """The folder for a test's own files (TMPDIR) where the Makefile's, the build folder, is on a Windows drive (WSL's /mnt/d, 9p): there is no file mode, no case, no fallocate and no order
    of names and times there, and the tests are about those. None: the build folder does"""
    t = subprocess.run(['stat', '-f', '-c', '%T', str(OUT)], capture_output=True, text=True).stdout.strip()
    return tempfile.mkdtemp(prefix='arm64-tests-', dir='/var/tmp') if t in ('v9fs', '9p', 'drvfs', 'fuseblk') else None


def main():
    global TESTS, OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--game', required=True)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--timeout', type=int, default=180, help='seconds for one test')
    ap.add_argument('only', nargs='*', help='tests to run (t_fs ...); all of them without')
    ap.add_argument('--tests', type=Path, default=TESTS, help='the tests folder (its Makefile)')
    a = ap.parse_args()
    TESTS = a.tests.resolve()
    OUT = TESTS / B
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    env = tools()
    mk = ['make', '--no-print-directory', f'GAME={a.game}', f'B={B}', f'CLANG={HERE}/cc', 'QUIET=']
    subprocess.run([*mk, f'../gen/{a.game}/game_profile.h'], cwd=TESTS, check=True, stdout=subprocess.DEVNULL)
    library(env, a.game)
    # what `run` would do, from an empty build folder's point of view (-B): the programs to build, then the lines that run one
    lines = subprocess.run([*mk, '-n', '-B', 'run'], cwd=TESTS, capture_output=True, text=True).stdout.replace('\\\n', ' ').splitlines()
    prog = re.compile(rf'(?:{re.escape(str(OUT))}|(?<![\w/.]){B})/((?:\w+/)*t_\w+)(?![\w./])')
    script = re.compile(r'python\S* (test_\w+)\.py')   # a Python test of one of the programs
    built, runs = [], []
    for s in dict.fromkeys(x.strip() for x in lines):
        m = re.search(r'arm64/cc.* -o (\S+)', s)
        if m:
            if not m[1].endswith('.o'):
                built.append(m[1])
        elif prog.search(s) and not re.match(r'(sed|mkdir|rm|ar|tr|cp|awk) [^&]*$', s):
            runs.append((prog.search(s)[1].rsplit('/', 1)[-1], s))
        elif script.search(s):
            runs.append((script.search(s)[1], s))
    sel = lambda n: n not in SKIP and (not a.only or n in a.only)
    built = [x for x in dict.fromkeys(built) if sel(Path(x).name) or (x.endswith('.so') and not a.only)]
    h = hashlib.sha256()   # make knows a test's own files; what every test is built with is known here
    for p in [*sorted(HERE.rglob('*')), TESTS / '../plat/plat_android.c', TESTS / '../plat/plat.h', TESTS / '../hle_bigstack.c']:
        if p.is_file() and p.name != 'run.py':
            h.update(p.read_bytes())
    stamp = OUT / 'with'
    same = stamp.exists() and stamp.read_text() == h.hexdigest()
    for x in built:   # a wrapped program is as old as its .elf
        p = TESTS / x
        if not same:
            p.unlink(missing_ok=True)
            Path(f'{p}.elf').unlink(missing_ok=True)
        if Path(f'{p}.elf').exists() and p.exists():
            Path(f'{p}.elf').replace(p)
    stamp.write_text(h.hexdigest())
    log = ''
    dirs = {}
    for x in built:   # a mod library's tests have a Makefile of their own
        m = re.match(re.escape(str(OUT)) + r'/mod_(\w+)/', x)
        dirs.setdefault(f'../../mods/{m[1]}/tests' if m else '.', []).append(x)
    for d, xs in dirs.items():
        log += subprocess.run([*mk, '-C', d, *([f'B={Path(xs[0]).parent}'] if d != '.' else []), '-k', f'-j{a.jobs}', *xs], cwd=TESTS, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors='replace').stdout
    res = OUT / 'results'
    shutil.rmtree(res, ignore_errors=True)
    res.mkdir()
    (res / 'build.log').write_text(log)
    wrap()
    unbuilt = [Path(x).name for x in built if not (TESTS / x).exists()]
    t1 = time.time()
    env['ASAN_OPTIONS'] = 'detect_leaks=0:' + env.get('ASAN_OPTIONS', '')   # LeakSanitizer stops threads with ptrace, which qemu's user mode does not have
    env['UBSAN_OPTIONS'] = 'print_stacktrace=1:' + env.get('UBSAN_OPTIONS', '')

    tmp = scratch()
    groups = {}
    for n, s in runs:
        if tmp:
            s = s.replace(f'TMPDIR="{OUT}"', f'TMPDIR="{tmp}"')
        if sel(n) and n not in unbuilt:
            groups.setdefault(n, []).append(s)

    def one(n):
        t, ok, why = time.time(), True, ''
        with open(res / f'{n}.log', 'ab') as log:
            for s in groups[n]:   # one after another: they may share files
                log.write(f'$ {s}\n'.encode())
                log.flush()
                p = subprocess.Popen(['sh', '-c', s], cwd=TESTS, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
                try:
                    c = p.wait(a.timeout)
                except subprocess.TimeoutExpired:
                    c = f'no end in {a.timeout} s'
                    os.killpg(p.pid, 9)
                    p.wait()
                if c:
                    ok, why = False, why or f'{c if isinstance(c, str) else "exit " + str(c)}: {s[:150]}'
        return n, ok, why, time.time() - t
    with ThreadPoolExecutor(a.jobs) as ex:
        got = list(ex.map(one, groups))
    again = {}
    for n, ok, why, _ in got:
        if not ok and n not in KNOWN:   # alone: a test that measures time may only have lacked the processor
            again[n] = one(n)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    bad, late = [], []
    for n, ok, why, s in got:
        if n in KNOWN:
            print(f'{"known" if not ok else "PASSES NOW"}  {n}: {KNOWN[n][0]}: {KNOWN[n][1]}')
        elif not ok:
            (late if again[n][1] else bad).append((n, why))
    for n, why in NO_RACES.items():
        if n in groups:
            print(f'not checked for races  {n}: {why}')
    for n in unbuilt:
        print(f'DOES NOT BUILD  {n} ({B}/results/build.log)')
    for n, why in bad:
        print(f'FAILS  {n}: {why} ({B}/results/{n}.log)')
    for n, why in late:
        print(f'passes alone, not beside others  {n}: {why}')
    if not a.only:
        for n, (kind, why) in SKIP.items():
            if glob.glob(f'{TESTS}/{n}.*'):
                print(f'not run  {n}: {kind}: {why}')
    print('slowest: ' + ', '.join(f'{n} {s:.0f} s' for n, _, _, s in sorted(got, key=lambda g: -g[3])[:6]))
    good = sum(ok for _, ok, _, _ in got) + len(late)
    print(f'{good} of {len(got) + len(unbuilt)} tests pass on arm64 (built in {t1 - t0:.0f} s, run in {time.time() - t1:.0f} s)')
    sys.exit(bool(bad or unbuilt))


if __name__ == '__main__':
    main()
