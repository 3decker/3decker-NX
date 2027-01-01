"""A game with several registered builds (Mario Kart World 1.0.0 and 1.8.0: the same game, another module set and another RomFS) packs from a dump of either:
scripts/pack_android.py dump_modules takes the modules of the build row a dump matches, and optional_keys reads a profile's shader_optional.tsv, the shader keys only some builds have."""
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any, Callable   # PEANUTS(upstream-candidate): independently loaded fixture module and optional profile hook.

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('pack_android', REPO / 'scripts/pack_android.py')
assert spec is not None and spec.loader is not None   # PEANUTS(upstream-candidate): required fixture loader.
pa: Any = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
sys.path.insert(0, str(REPO / 'dm/tools'))
import nso_match   # noqa: E402

A, B, C, D = ('%032x' % n for n in (1, 2, 3, 4))   # build IDs


class Profile:   # what dump_modules asks of a game profile
    # PEANUTS(upstream-candidate): attributes supplied by individual synthetic profiles.
    id: str
    get: Callable[..., str | None]
    dir = Path('.')
    def __init__(self, modules, builds): self._m, self._b = modules, builds
    def words(self, key): return self._m.split()
    def builds(self): return self._b
    def build_modules(self): return {}


def nso(path, build_id):
    path.write_bytes(b'NSO0' + bytes(0x3c) + bytes.fromhex(build_id) + bytes(0x10))


class DumpModules(unittest.TestCase):
    G = Profile('main subsdk0 subsdk1 sdk', {'v0': {'display': '1.0.0', 'main': A, 'subsdk0': B, 'sdk': C},
                                             'v524288': {'display': '1.8.0', 'main': D, 'subsdk0': C, 'subsdk1': B, 'sdk': A}})

    def exefs(self, files):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for n, i in files.items(): nso(d / n, i)
        return d

    def test_every_module_there(self):
        self.assertEqual(pa.dump_modules(self.G, self.exefs({'main': D, 'subsdk0': C, 'subsdk1': B, 'sdk': A})), ['main', 'subsdk0', 'subsdk1', 'sdk'])

    def test_modules_in_another_slot(self):   # 3DECKER-NX: Absolum 1.23's movie module is subsdk0, which up to 1.1.2 is NVIDIA's Vulkan driver, never loaded
        class Moved(Profile):
            def build_modules(self): return {'v720896': ['main', 'subsdk0', 'sdk']}
        g = Moved('main subsdk2 sdk', {'v458752': {'display': '1.1.2', 'main': A, 'subsdk2': B, 'sdk': C}, 'v720896': {'display': '1.23', 'main': D, 'subsdk0': B, 'sdk': A}})
        self.assertEqual(pa.dump_modules(g, self.exefs({'main': D, 'subsdk0': B, 'subsdk1': C, 'sdk': A})), ['main', 'subsdk0', 'sdk'])
        self.assertEqual(pa.dump_modules(g, self.exefs({'main': A, 'subsdk0': D, 'subsdk1': C, 'subsdk2': B, 'sdk': C})), ['main', 'subsdk2', 'sdk'])   # the older build: its own subsdk0 stays out
        self.assertEqual(pa.dump_modules(g, self.exefs({'main': B, 'subsdk0': B, 'sdk': A})), ['main', 'sdk'])   # of no row: as before

    def test_build_modules_row(self):
        import game
        def profile(row):
            d = Path(self.enterContext(tempfile.TemporaryDirectory())) / '0100000000000000'; d.mkdir()
            (d / 'game.tsv').write_text(f'title_id\t0100000000000000\nname\tx\nmodules\tmain sdk\nbuild\tv0\t1.0\tmain={A}\tsubsdk0={B}\tsdk={C}\nbuild_modules\t{row}\n', encoding='utf-8')
            return game.load(str(d) + os.sep)
        self.assertEqual(profile('v0\tmain subsdk0 sdk').build_modules(), {'v0': ['main', 'subsdk0', 'sdk']})
        for bad in ('v1\tmain sdk', 'v0\tmain subsdk1 sdk', 'v0\tsubsdk0 sdk', 'v0'):
            with self.assertRaises(ValueError): profile(bad).build_modules()

    def test_build_with_one_module_less(self):
        self.assertEqual(pa.dump_modules(self.G, self.exefs({'main': A, 'subsdk0': B, 'sdk': C})), ['main', 'subsdk0', 'sdk'])

    def test_unregistered_set_takes_the_modules_there(self):
        self.assertEqual(pa.dump_modules(self.G, self.exefs({'main': A, 'subsdk0': D, 'sdk': C})), ['main', 'subsdk0', 'sdk'])   # ids of no row: Try anyway

    def test_a_module_no_row_names_is_said(self):   # 3DECKER-NX: another edition of a game can have the profile's main and another sdk: what nobody compares is in the log
        g = types.SimpleNamespace(builds=lambda: {'v0': {'display': '1.0', 'main': 'a', 'sdk': 'b'}, 'v1': {'display': '1.1', 'main': 'c'}})
        self.assertEqual(pa.unnamed(g, ['main', 'subsdk0', 'sdk']), ['subsdk0'])
        self.assertEqual(pa.unnamed(types.SimpleNamespace(builds=lambda: {}), ['main']), [])

    def test_no_main_is_left_to_the_caller(self):
        self.assertEqual(pa.dump_modules(self.G, self.exefs({'subsdk0': D, 'sdk': C})), ['main', 'subsdk0', 'subsdk1', 'sdk'])   # the caller says what is missing


class OptionalKeys(unittest.TestCase):
    def test_file(self):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d / 'shader_optional.tsv').write_text('# comment\n00aa\t1.0.0\n11bb\t1.8.0\n', encoding='utf-8', newline='')
        g = Profile('main', {}); g.dir = d
        self.assertEqual(pa.optional_keys(g), {'00aa', '11bb'})
        g.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(pa.optional_keys(g), set())


class SplitAbsent(unittest.TestCase):
    """split_shaders: the keys of the profile's map that the dump lacks and shader_optional.tsv names go to <package>/_absent.tsv; any other missing key stops the pack"""

    def run_split(self, dump_keys, optional):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        prof = root / 'profile'; prof.mkdir()
        row = lambda k: f'cs_x.bin\t0\tcompute\t{k}\tsrc\n'
        (prof / 'shader_map.tsv').write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(row(k) for k in ('k1', 'k2', 'k3')), encoding='utf-8', newline='')
        if optional: (prof / 'shader_optional.tsv').write_text(''.join(f'{k}\t1.0.0\n' for k in optional), encoding='utf-8', newline='')
        g = Profile('main', {}); g.dir = prof; g.id = '0000000000000000'
        def fake_run(cmd, env=None):   # shader_split.py: <romfs> <main> <pkg> <map> <facts> <pairs> <pso_pairs>
            Path(cmd[4]).mkdir(parents=True)
            Path(cmd[5]).write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(row(k) for k in dump_keys), encoding='utf-8', newline='')
            for f in cmd[6:]: Path(f).write_text('', encoding='utf-8', newline='')
            return type('R', (), {'returncode': 0})()
        args = type('A', (), {'shader_python': None})()
        pkg = root / 'pkg'
        old = pa.subprocess.run, pa.shader_python, pa.child_env
        pa.subprocess.run, pa.shader_python, pa.child_env = fake_run, lambda *a, **k: 'python', lambda **k: {}
        try: pa.split_shaders(args, g, root / 'v', pkg, (root / 'romfs', root / 'exefs'))
        finally: pa.subprocess.run, pa.shader_python, pa.child_env = old
        return pkg

    def test_optional_keys_are_listed(self):
        pkg = self.run_split(['k1', 'k2'], ['k3'])
        self.assertEqual((pkg / '_absent.tsv').read_text(encoding='utf-8'), 'k3\n')

    def test_complete_dump_has_no_list(self):
        pkg = self.run_split(['k1', 'k2', 'k3'], ['k3'])
        self.assertFalse((pkg / '_absent.tsv').exists())

    def test_other_missing_key_stops(self):
        with self.assertRaises(pa.Error) as e: self.run_split(['k1'], ['k3'])
        self.assertIn('lack 1 of the 3', str(e.exception))

    # PEANUTS begin: tables that are the union of two versions (game.tsv shader_versions), a dump of one of them (may_lack)
    def union(self, versions='v100 v200'):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        prof = root / 'profile'; prof.mkdir()
        srcs = {'k1': '/Common/a.ptcl#BNSH@0x1', 'k2': 'main#BNSH@0x2', 'k3': '/v200/Common/a.ptcl#BNSH@0x3', 'k4': 'main@v200#BNSH@0x4'}
        row = lambda k: f'cs_x.bin\t0\tcompute\t{k}\t{srcs[k]}\n'
        (prof / 'shader_map.tsv').write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(row(k) for k in srcs), encoding='utf-8', newline='')
        g = Profile('main', {}); g.dir = prof; g.id = '0000000000000000'; g.words = lambda key: versions.split() if key == 'shader_versions' else ['main']
        def split(dump_keys, ver):
            def fake_run(cmd, env=None):
                Path(cmd[4]).mkdir(parents=True)
                Path(cmd[5]).write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(row(k) for k in dump_keys), encoding='utf-8', newline='')
                for f in cmd[6:]: Path(f).write_text('', encoding='utf-8', newline='')
                return type('R', (), {'returncode': 0})()
            args = type('A', (), {'shader_python': None, 'pack_ver': ver, 'dlc_count': 0})()
            pkg = root / f'pkg{len(list(root.iterdir()))}'
            (root / 'romfs').mkdir(exist_ok=True)
            old = pa.subprocess.run, pa.shader_python, pa.child_env
            pa.subprocess.run, pa.shader_python, pa.child_env = fake_run, lambda *a, **k: 'python', lambda **k: {}
            import contextlib, io
            said = io.StringIO()
            try:
                with contextlib.redirect_stdout(said): pa.split_shaders(args, g, root / 'v', pkg, (root / 'romfs', root / 'exefs'))
            finally: pa.subprocess.run, pa.shader_python, pa.child_env = old
            return pkg, said.getvalue()
        return g, split

    def test_a_dump_of_one_listed_version_builds(self):
        g, split = self.union()
        self.assertEqual(pa.other_versions(g, 100), ['v200'])
        self.assertEqual(pa.other_version_keys(g, 100), {'k3', 'k4'})
        pkg, said = split(['k1', 'k2'], 100)
        self.assertEqual((pkg / '_absent.tsv').read_text(encoding='utf-8'), 'k3\nk4\n')
        self.assertIn('shaders: 2 of 4 shaders in this app\'s table belong to other versions of the game (v200): not needed for v100\n', said)
        self.assertEqual(pa.absent_optional(g, pkg, 100), {'k3', 'k4'}, 'the library is built without them, as for shader_optional.tsv')
        self.assertEqual(pa.absent_optional(g, pkg), set(), 'not without the dump\'s version')

    def test_a_middle_versions_shaders_are_not_called_unneeded(self):   # 3DECKER-NX
        g, split = self.union('v100 v200 v300')
        _, said = split(['k1', 'k2'], 300)
        self.assertIn("2 of 4 shaders in this app's table were first seen in an earlier version of the game and are not in this dump: v300 may ask for them (k3, k4)\n", said)
        self.assertNotIn('not needed', said)
        _, said = split(['k1', 'k2'], 100)
        self.assertIn('not needed for v100', said); self.assertNotIn('may ask', said)

    def test_an_unlisted_version_is_refused_as_before(self):
        g, split = self.union()
        self.assertEqual(pa.other_version_keys(g, 300), set())
        with self.assertRaises(pa.Error) as e: split(['k1', 'k2'], 300)
        self.assertIn('lack 2 of the 4', str(e.exception)); self.assertIn('the dump is of another version or incomplete', str(e.exception))
        self.assertNotIn('DLC', str(e.exception), 'a union of versions: a missing file is not called add-on content')

    def test_all_versions_keys_are_required_otherwise(self):
        g, split = self.union()
        pkg, said = split(['k1', 'k2', 'k3', 'k4'], 100)   # nothing lacking
        self.assertFalse((pkg / '_absent.tsv').exists()); self.assertNotIn('other versions', said)
        with self.assertRaises(pa.Error) as e: split(['k1', 'k3', 'k4'], 100)   # an untagged shader missing: the versions do not explain it
        self.assertIn('lack 1 of the 4', str(e.exception))
        with self.assertRaises(pa.Error): split(['k1', 'k3', 'k4'], 200)   # the tags do not say what a later version dropped
        g1, split1 = self.union('v100')   # one version: every key
        self.assertEqual(pa.other_version_keys(g1, 100), set())
        with self.assertRaises(pa.Error): split1(['k1', 'k2'], 100)
        g2, _ = self.union('v100 v2000')   # v200 is not v2000
        self.assertEqual(pa.other_version_keys(g2, 100), set())

    def test_mario_kart_8_deluxe_is_two_versions(self):   # the profile as it is: 135 of 29,785 rows are 4.0.1's own
        g = pa.game.load('0100152000022000')
        self.assertEqual(pa.shader_versions(g), ['v1441792', 'v1507328'])
        self.assertEqual(len(pa.other_version_keys(g, 1441792)), 135)
        self.assertEqual(len(pa.map_keys(g.dir / 'shader_map.tsv')), 29785)
        self.assertEqual(pa.other_version_keys(g, 1507328), set(), 'what 4.0.1 dropped of 4.0.0 is not in the tags')
        # ... so shader_optional.tsv names it: 134 effect shaders of 4.0.0's common.ptcl that 4.0.1's rebuilt file no longer has (a 4.0.1 dump packs)
        named = {l.split('\t')[0] for l in (g.dir / 'shader_optional.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')}
        self.assertEqual(len(named), 134)
        self.assertTrue(named <= pa.map_keys(g.dir / 'shader_map.tsv'))
        self.assertFalse(named & pa.other_version_keys(g, 1441792), 'none of them is one of 4.0.1\'s own')

    def test_super_mario_bros_wonder_names_both_sides(self):   # its shader_optional.tsv already names each version's own keys: the tags agree with it
        g = pa.game.load('010015100B514000')
        tagged = pa.other_version_keys(g, 0)
        named = {l.split('\t')[0] for l in (g.dir / 'shader_optional.tsv').read_text(encoding='utf-8').splitlines() if '(v327680) only' in l}
        self.assertEqual(tagged, named); self.assertEqual(len(tagged), 3457)
    # PEANUTS end

    def test_xenoblade_chronicles_2_without_its_first_addon(self):
        """3DECKER-NX (report #750): the map has 2,834 shaders found only in the first add-on. shader_optional.tsv names exactly those: a dump without it packs, and one that
        lacks a shader of the game itself does not"""
        g = pa.game.load('0100E95004038000')
        rows = [l.split('\t') for l in (g.dir / 'shader_map.tsv').read_text(encoding='utf-8').splitlines()]; rows = [c for c in rows if len(c) > 4 and c[0].endswith('.bin')]
        addon = {c[3] for c in rows if c[4].startswith('/aoc/')}; every = pa.map_keys(g.dir / 'shader_map.tsv')
        self.assertEqual((len(addon), len(every)), (2834, 15572)); self.assertEqual({c[4].split('#')[0].split('/')[1:4][2] for c in rows if c[3] in addon}, {'aoc1.ard'})
        self.assertEqual(pa.optional_keys(g), addon)
        pkg = Path(self.enterContext(tempfile.TemporaryDirectory())); own = next(c[3] for c in rows if not c[4].startswith('/aoc/'))
        for absent, ok in ((addon, True), (addon | {own}, False)):
            (pkg / '_absent.tsv').write_text(''.join(k + '\n' for k in sorted(absent)), encoding='utf-8', newline='')
            self.assertEqual(pa.absent_optional(g, pkg, 983040), absent if ok else set())

    def test_lego_city_undercover_without_the_base_main(self):
        """3DECKER-NX (report #3859): the map was made from the base and update 1.0.3 together, so it has 331 shaders of the main that the update replaces. shader_optional.tsv
        names exactly those: a dump of 1.0.3 packs, and one that lacks a shader of the update's main or of the archives does not"""
        g = pa.game.load('010085500130A000')
        rows = [l.split('\t') for l in (g.dir / 'shader_map.tsv').read_text(encoding='utf-8').splitlines()]; rows = [c for c in rows if len(c) > 4 and c[0].endswith('.bin')]
        base = {c[3] for c in rows if c[4].startswith('main#')}; update = {c[3] for c in rows if c[4].startswith('main@196608#')}; dat = {c[3] for c in rows if c[4].startswith('/')}
        self.assertEqual((len(base), len(update), len(base | update | dat)), (331, 331, 24393)); self.assertFalse(base & (update | dat))
        self.assertEqual(pa.optional_keys(g), base)
        pkg = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for absent, ok in ((base, True), (base | {min(update)}, False), (base | {min(dat)}, False)):
            (pkg / '_absent.tsv').write_text(''.join(k + '\n' for k in sorted(absent)), encoding='utf-8', newline='')
            self.assertEqual(pa.absent_optional(g, pkg, 196608), absent if ok else set())

    def test_missing_shaders_name_the_addon_content(self):   # PEANUTS: a dump without its DLC file was told "another version or incomplete" (no game is known that needs it; a profile of one version only)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        prof, rd = root / 'profile', root / 'romfs'; prof.mkdir(); (rd / 'Common/agl.sarc').parent.mkdir(parents=True)
        (rd / 'Common/agl.sarc').write_text('x', encoding='utf-8', newline=''); (rd / 'Course').mkdir()
        rows = [('k1', '/Common/agl.sarc/agl_common.sharcb#BAHS@0x10'), ('k2', '/Course/Dlc/course.ptcl#BNSH@0xab000#var0'), ('k3', '/Course/Dlc/course.ptcl#BNSH@0x1#var1'),
                ('k4', 'main#BNSH@0x128f000#var0')]
        (prof / 'shader_map.tsv').write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'cs_x.bin\t{i}\tcompute\t{k}\t{s}\n' for i, (k, s) in enumerate(rows)), encoding='utf-8', newline='')
        g = Profile('main', {}); g.dir = prof
        said = pa.lacking_shaders(g, rd, ['k2', 'k3'], 4, 0, root / 'tmp')   # their file is not there, and the dump has no add-on content
        self.assertIn('lack 2 of the 4 in the profile\'s shader_map.tsv (e.g. k2, k3): all of them come from files the game files do not have (e.g. /Course/Dlc/course.ptcl)', said)
        self.assertIn('one possible reason (not seen with any game yet) is that these files belong to add-on content (DLC) that was not part of the import', said)
        self.assertIn('add the DLC .nsp to the command line, with --force-nup', said)
        self.assertNotIn('another version', said); self.assertNotIn('usually', said, 'no more is said than the files show')
        said = pa.lacking_shaders(g, rd, ['k1', 'k2', 'k3'], 4, 0, root / 'tmp')   # one of the missing shaders comes from a file that is there: DLC does not explain the dump
        self.assertIn('lack 3 of the 4', said); self.assertIn('2 of them from files the game files do not have (e.g. /Course/Dlc/course.ptcl): the dump is of another version or incomplete', said)
        self.assertNotIn('DLC', said)
        said = pa.lacking_shaders(g, rd, ['k2', 'k3'], 4, 0, root / 'tmp', True)   # PEANUTS: tables of several versions: not called DLC
        self.assertIn('the dump is of another version or incomplete', said); self.assertNotIn('DLC', said)
        said = pa.lacking_shaders(g, rd, ['k2', 'k3'], 4, 1, root / 'tmp')   # the same with add-on content in the dump: not the DLC
        self.assertIn('2 of them from files the game files do not have (e.g. /Course/Dlc/course.ptcl): the dump is of another version or incomplete', said)
        self.assertNotIn('DLC', said)
        said = pa.lacking_shaders(g, rd, ['k1', 'k4'], 4, 0, root / 'tmp')   # the container is there (its shaders differ), and main always is
        self.assertIn('lack 2 of the 4 in the profile\'s shader_map.tsv (e.g. k1, k4): the dump is of another version or incomplete', said)
        self.assertNotIn('DLC', said)
        said = pa.lacking_shaders(g, rd, ['k2'], 4, None, root / 'tmp')   # how much add-on content the dump has is not known: the old words, the DLC as a possibility
        self.assertIn('the dump is of another version or incomplete', said); self.assertIn('when the game has add-on content (DLC), it may not have been part of the import', said)

    def test_addon_content_is_named_only_for_the_one_version_the_tables_are_of(self):   # PEANUTS: the call in split_shaders (lacking_shaders' multi)
        for versions, ver, dlc in (('v100', 100, True), ('v100', 200, False), ('v100 v200', 100, False), ('', 100, False), ('v100', None, False)):
            g, split = self.union(versions)
            (g.dir / 'shader_map.tsv').write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(
                f'cs_x.bin\t0\tcompute\t{k}\t{s}\n' for k, s in (('k1', 'main#BNSH@0x2'), ('k2', '/Course/Dlc/course.ptcl#BNSH@0x1'))), encoding='utf-8', newline='')
            with self.assertRaises(pa.Error) as e: split(['k1'], ver)   # k2's file is not in the dump, and the dump has no add-on content
            self.assertIn('lack 1 of the 2', str(e.exception))
            self.assertEqual('DLC' in str(e.exception), dlc, (versions, ver))

    # PEANUTS begin: a split that reads no shader is a failure, unless the profile says the game has no NVN shaders 
    def empty(self, note=None, capture=None, map_rows=()):
        g, split = self.union('v100')
        (g.dir / 'shader_map.tsv').write_text('# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'cs_x.bin\t0\tcompute\t{k}\tmain#BNSH@0x2\n' for k in map_rows), encoding='utf-8', newline='')
        if note is not None: g.get = lambda key, default=None: note if key == 'shader_note' else default
        if capture: (g.dir / capture).write_text('', encoding='utf-8', newline='')
        return g, split

    def test_a_split_without_shaders_stops(self):
        g, split = self.empty(note='Some Game shaders (provisional profile; none read yet)')
        self.assertFalse(pa.no_nvn_shaders(g))
        with self.assertRaises(pa.Error) as e: split([], 100)
        self.assertIn('the shader split read no shader', str(e.exception)); self.assertIn('--no-shaders packs the code alone', str(e.exception))
        self.assertEqual([p.name for p in g.dir.parent.iterdir() if p.name.startswith('pkg') and not p.name.endswith('.tmp')], [], 'no package is left for a library build')
        g, split = self.empty(map_rows=['k1'])   # with rows in the profile's map too: the same words, not "lack 1 of the 1"
        with self.assertRaises(pa.Error) as e: split([], 100)
        self.assertIn('the shader split read no shader', str(e.exception))

    def test_a_game_without_nvn_shaders_packs_an_empty_split(self):
        for kw in ({'note': 'Hades has no NVN shaders (its SPIR-V shaders go through the Vulkan layer)'}, {'capture': 'gl_capture.tsv'}, {'capture': 'vk_capture.tsv'}):
            g, split = self.empty(**kw)
            self.assertTrue(pa.no_nvn_shaders(g), kw)
            pkg, _ = split([], 100)
            self.assertTrue(pkg.is_dir(), kw)

    def test_the_profiles_say_which_games_have_no_nvn_shaders(self):   # the profiles as they are: every map without rows, and what its profile says
        none = sorted(d.name for d in (REPO / 'dm/games').iterdir() if (d / 'shader_map.tsv').is_file() and not pa.map_keys(d / 'shader_map.tsv'))
        said = [t for t in none if pa.no_nvn_shaders(pa.game.load(t))]
        self.assertEqual([t for t in none if t not in said], [], 'a profile with an empty map says why')
        self.assertIn('0100535012974000', said, 'Hades')
        for t in none:   # pack_shaders asks before it takes a package or a library an earlier run left
            if t in said: pa.require_shaders(pa.game.load(t))
            else:
                with self.assertRaises(pa.Error) as e: pa.require_shaders(pa.game.load(t))
                self.assertIn('has no shader in its shader_map.tsv', str(e.exception))
        pa.require_shaders(pa.game.load('0100152000022000'))   # a map with rows: nothing to ask
        src = (REPO / 'scripts/pack_android.py').read_text(encoding='utf-8')
        body = src[src.index('def pack_shaders('):]
        self.assertLess(body.index('require_shaders(g)'), body.index('library_current(lib, g)'), 'before a cached library is taken')
    # PEANUTS end

    def test_absent_optional(self):
        """pack_shaders builds the library without the keys of _absent.tsv only when the profile's shader_optional.tsv names every one"""
        pkg = self.run_split(['k1', 'k2'], ['k3'])
        g = Profile('main', {}); g.dir = pkg.parent / 'profile'
        self.assertEqual(pa.absent_optional(g, pkg), {'k3'})
        (pkg / '_absent.tsv').write_text('k2\nk3\n', encoding='utf-8', newline='')
        self.assertEqual(pa.absent_optional(g, pkg), set(), 'k2 is not optional')
        (pkg / '_absent.tsv').unlink()
        self.assertEqual(pa.absent_optional(g, pkg), set())


class MarioKartWorldOptional(unittest.TestCase):
    """Mario Kart World 1.8.0 as update 917504 (Forgejo #50): its split lacks only the profile's optional key, which the profile's map has"""

    def test_profile(self):   # PEANUTS begin: Mario Kart World is a Switch 2 profile Peanuts Native does not carry; Mario Kart 8 Deluxe's optional keys
        d = REPO / 'dm/games/0100152000022000'   # (4.0.0 / 4.0.1, Peanuts' own list) are checked the same way
        g = Profile('main', {}); g.dir = d
        self.assertTrue(pa.optional_keys(g))
        self.assertLessEqual(pa.optional_keys(g), pa.map_keys(d / 'shader_map.tsv'))   # PEANUTS end


# PEANUTS begin: the Sparking! ZERO profile combines two observed shader sets and gates its cuts on the base build.
class SparkingZeroBuilds(unittest.TestCase):
    def test_build_ids_and_cuts(self):
        g = pa.game.load('010035F022078000')
        builds = g.builds()
        self.assertEqual(g.get('package'), 'v327680')
        self.assertEqual(list(builds), ['v0', 'v327680'])
        self.assertEqual(builds['v0']['main'], '764daf48e0d3500e369c1baffa5159d6')
        self.assertEqual(builds['v327680']['main'], '68edafd68c7bc1a1af50b82aac838018')
        for build in builds.values():
            ids = {module: build[module] for module in g.words('modules')}
            self.assertEqual(pa.unregistered(g, ids), {})
        self.assertEqual(set(pa.unregistered(g, {'main': D})), {'main'})

        self.assertEqual(set(nso_match.read_patch_table(str(g.table('patches.tsv')))['CUTS']), {builds['v0']['main']})   # its cuts, as data rows

    def test_each_version_only_omits_the_other_versions_keys(self):
        g = pa.game.load('010035F022078000')
        keys = pa.map_keys(g.table('shader_map.tsv'))
        omitted_on_base = pa.may_lack(g, 0)
        omitted_on_update = pa.may_lack(g, 327680)
        self.assertEqual(len(keys), 15293)
        self.assertEqual(len(omitted_on_base), 1524)
        self.assertEqual(len(omitted_on_update), 451)
        self.assertTrue(omitted_on_base.isdisjoint(omitted_on_update))
        self.assertEqual(pa.may_lack(g, 655360), set())
        for line in g.table('shader_pairs.tsv').read_text(encoding='utf-8').splitlines():
            if not line or line.startswith('#'):
                continue
            pair = set(line.split('\t'))
            self.assertLessEqual(pair, keys)
            self.assertTrue(pair.isdisjoint(omitted_on_base) or pair.isdisjoint(omitted_on_update))
# PEANUTS end


if __name__ == '__main__':
    unittest.main()
