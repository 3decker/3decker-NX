"""3DECKER-NX: one Switch 2 host for every game. The APK carries libnxhost_generic.so and, per game, the data its own host (libnxhost_<title ID>.so) had compiled
in: s2/dm/games/game.py hostprofile writes assets/hostprofile/<id>/profile.tsv (every #define of the game's game_profile.h) and copies the profile's binary files
(shader_edits*.bin, vk_prewarm.bin, vk_progs.bin); s2/dm/host/game_rt.c loads them at launch (Native.load -> configureNamed).

Proved here for every game of s2/android/app/gradle.properties nxGames that is not in nxNamedHosts:
  - the data carries every #define of the named header, value for value, and the binary files byte for byte (always);
  - compiled and run on this computer (needs a C compiler: NX_HOST_CC="<command>", else cc / clang / gcc / zig cc on PATH; skipped without one), the loader fills
    dm_rt with exactly the values the named host compiles in (s2/dm/host/tests/t_game_rt.c: the named header's macros as each part of the host declares them, against
    dm_rt_load_named), and a changed value is caught;
  - the shared host's own defaults (game.py generic-header DM_RT_DEFAULTS) parse.
Run: python -I -X utf8 -m unittest dm/tools/tests/test_s2_generic_host.py (from the repository root)"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
S2 = ROOT / 's2'
GAME_PY = S2 / 'dm/games/game.py'
PROPS = S2 / 'android/app/gradle.properties'
HOST_FILES = ('shader_edits.bin', 'shader_edits_optional.bin', 'vk_prewarm.bin', 'vk_progs.bin')


def prop(name):
    for line in PROPS.read_text(encoding='utf-8').splitlines():
        if line.startswith(name + '='): return [g.strip() for g in line.split('=', 1)[1].split(',') if g.strip()]
    return []


def shared_games():
    named = set(prop('nxNamedHosts'))
    return [g for g in prop('nxGames') if g not in named]


def game_py(*args):
    r = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(GAME_PY), *map(str, args)], capture_output=True, text=True, encoding='utf-8', timeout=120)
    if r.returncode: raise AssertionError(f'game.py {" ".join(map(str, args))}: {r.stdout}{r.stderr}')
    return r.stdout


def host_cc():
    """the C compiler command for this computer, or None"""
    env = os.environ.get('NX_HOST_CC')
    if env: return shlex.split(env, posix=os.name != 'nt')
    for c in ('cc', 'clang', 'gcc'):
        if shutil.which(c): return [c]
    if shutil.which('zig'): return ['zig', 'cc']
    return None


def defines(header_text):
    return {m[1]: m[2] for m in re.finditer(r'^#define (DM_GAME_[A-Z0-9_]+) (.*)$', header_text, re.M)}


class HostProfileData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='s2gh-'))
        cls.games = shared_games()

        def make(g):
            game_py('header', g, cls.tmp / 'gen' / g / 'game_profile.h')
            game_py('seed', g, cls.tmp / 'gen' / g / 'vk_prewarm_seed.h')
            game_py('hostprofile', g, cls.tmp / 'hp' / g)
        with ThreadPoolExecutor(8) as ex: list(ex.map(make, cls.games))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_every_game_listed(self):
        self.assertGreaterEqual(len(self.games), 1, 'no game on the shared host')
        self.assertTrue(set(prop('nxNamedHosts')) <= set(prop('nxGames')), 'nxNamedHosts names a game outside nxGames')

    def test_data_is_the_named_header(self):
        for g in self.games:
            with self.subTest(game=g):
                want = defines((self.tmp / 'gen' / g / 'game_profile.h').read_text(encoding='utf-8', errors='replace'))
                data = (self.tmp / 'hp' / g / 'profile.tsv').read_bytes()
                self.assertNotIn(b'\r', data)
                lines = data.decode('utf-8').splitlines()
                self.assertTrue(lines[0].startswith('# nxhost profile 1 ' + g), lines[0])
                have = dict(line.split('\t', 1) for line in lines[1:])
                self.assertEqual(have, want)
                self.assertEqual(have['DM_GAME_ID'], f'"{g}"')

    def test_binary_files_are_the_profiles(self):
        for g in self.games:
            src = S2 / 'dm/games' / g
            for f in HOST_FILES:
                with self.subTest(game=g, file=f):
                    got = self.tmp / 'hp' / g / f
                    if (src / f).is_file(): self.assertEqual(got.read_bytes(), (src / f).read_bytes())
                    else: self.assertFalse(got.exists())

    def test_loader_equals_named_host(self):
        cc = host_cc()
        if not cc: self.skipTest('no C compiler for this computer (NX_HOST_CC, cc, clang, gcc or zig)')
        exe = '.exe' if os.name == 'nt' else ''
        base = [*cc, '-std=gnu11', '-O1', '-w', f'-I{S2 / "dm/host"}']
        obj = self.tmp / 'game_rt.o'
        r = subprocess.run([*base, '-c', '-o', str(obj), str(S2 / 'dm/host/game_rt.c')], capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr)

        def run(g):
            gen = self.tmp / 'gen' / g
            out = gen / ('t_game_rt' + exe)
            c = subprocess.run([*base, f'-I{gen}', '-o', str(out), str(S2 / 'dm/host/tests/t_game_rt.c'), str(obj)], capture_output=True, text=True, timeout=600)
            if c.returncode: return g, None, c.stderr
            src = S2 / 'dm/games' / g
            files = [str(src / f) if (src / f).is_file() else '-' for f in HOST_FILES[:2]]
            p = subprocess.run([str(out), str(self.tmp / 'hp' / g), *files], capture_output=True, text=True, timeout=120)
            # A changed value must be caught: the last number of the profile's DM_GAME_FPS_HOLD (0 / 1) flipped
            bad = self.tmp / 'bad' / g
            shutil.copytree(self.tmp / 'hp' / g, bad, dirs_exist_ok=True)
            t = (bad / 'profile.tsv').read_text(encoding='utf-8')
            t = re.sub(r'^(DM_GAME_FPS_HOLD\t)(\d)$', lambda m: m[1] + str(1 - int(m[2])), t, flags=re.M)
            (bad / 'profile.tsv').write_bytes(t.encode('utf-8'))
            q = subprocess.run([str(out), str(bad), *files], capture_output=True, text=True, timeout=120)
            return g, (p.returncode, p.stdout.strip(), q.returncode, q.stdout.strip()), ''
        with ThreadPoolExecutor(6) as ex: results = list(ex.map(run, self.games))
        report = []
        for g, res, err in results:
            with self.subTest(game=g):
                self.assertIsNotNone(res, f'{g}: t_game_rt did not build: {err}')
                rc, out, brc, bout = res
                report.append(out)
                self.assertEqual(rc, 0, out)
                self.assertTrue(out.startswith('same: ' + g), out)
                self.assertEqual(brc, 1, f'{g}: a changed DM_GAME_FPS_HOLD went unnoticed: {bout}')
                self.assertIn('DM_GAME_FPS_HOLD', bout)
        if os.environ.get('NX_HOST_VERBOSE'): print('\n' + '\n'.join(report))

    def test_shared_defaults_parse(self):
        cc = host_cc()
        if not cc: self.skipTest('no C compiler for this computer (NX_HOST_CC, cc, clang, gcc or zig)')
        gen = self.tmp / 'gen' / 'generic'
        game_py('generic-header', S2 / 'android/host/generic', gen / 'game_profile.h')
        main = gen / 'main.c'
        main.write_text('#include "game_rt.h"\n#include <stdio.h>\nint main(void) { struct dm_rt r; dm_rt_defaults(&r);\n'
                        '  printf("%s %d %d %s\\n", r.ue_fps_cvar, r.event_wait, r.fps_hold, r.render_default_out); return 0; }\n', encoding='utf-8')
        out = gen / ('defaults' + ('.exe' if os.name == 'nt' else ''))
        r = subprocess.run([*cc, '-std=gnu11', '-O1', '-w', '-DDM_GENERIC_HOST=1', f'-I{gen}', f'-I{S2 / "android/host/generic"}', f'-I{S2 / "dm/host"}',
                            '-o', str(out), str(main), str(S2 / 'dm/host/game_rt.c')], capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr)
        p = subprocess.run([str(out)], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.split(), ['t.MaxFPS', '1', '1', '1920x1080'])   # game.py's defaults: ue_fps_cvar, event_wait on, fps_hold on, android_window


class BuildWiring(unittest.TestCase):
    def test_gradle_builds_the_shared_host_and_its_data(self):
        t = (S2 / 'android/app/build.gradle').read_text(encoding='utf-8')
        self.assertIn("'-DNX_SHARED_HOST=ON'", t)
        self.assertIn('nxNamedHosts.collectMany { ["nxhost_$it"', t)
        self.assertNotIn('nxGames.collectMany { ["nxhost_$it"', t)
        self.assertIn("'hostprofile', g", t)
        self.assertIn("buildConfigField 'String', 'NX_NAMED_HOSTS'", t)

    def test_java_loads_the_shared_host_for_named_games(self):
        t = (S2 / 'android/app/src/main/java/dev/nxnative/android/Native.java').read_text(encoding='utf-8')
        self.assertIn('BuildConfig.NX_NAMED_HOSTS', t)
        self.assertIn('configureNamed(titleId, hostData(titleId).getPath())', t)
        for f in ('ondevice/java/dev/nxnative/android/OodleService.java', 'ondevice/java/dev/nxnative/android/GpuPrepareService.java'):
            s = (S2 / 'android/app/src' / f).read_text(encoding='utf-8')
            self.assertNotIn('"generic".equals(Native.host())', s, f)


if __name__ == '__main__':
    unittest.main()
