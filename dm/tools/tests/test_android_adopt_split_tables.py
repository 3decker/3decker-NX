"""3DECKER-NX: a listed Switch 1 profile that ships no shader table (nxnative's newer ones) takes the tables of the dump's own split at Prepare
(ShaderLibs.adoptSplitTables, as the Switch 2 side does since 6814746d2), and its library is current by the game its stamp names (Pack.libraryProblem, the
"dump:" inputs build.gradle writes for such a profile). A profile with its own map, and one whose game has no NVN shaders, stay as they are."""
import re
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ShaderLibsJvmTest.java'
RUNTIME = REPO / 'android/app/src/main/java/dev/peanuts/build/RuntimeShaderMap.java'
PACK_SERVICE = REPO / 'android/app/src/ondevice/java/dev/nxnative/android/PackService.java'
sys.path.insert(0, str(REPO / 'scripts'))
import pack_android   # noqa: E402

ROWS = '# kind: evidence\npackage\tindex\tstage\tdm_ctl_sha16\tsource\nvs_0.bin\t0\tvs\t00000000000000bb\t/x\n'


class Adopt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (shutil.which('javac') and shutil.which('java')): raise unittest.SkipTest('no JDK')
        cls.tmp = Path(tempfile.mkdtemp(prefix='adopt_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.tmp / 'classes'), str(JAVA / 'ShaderLibs.java'), str(TEST)], check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.ShaderLibsJvmTest', *map(str, a)],
                        capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def folder(self, name, **files):
        d = self.tmp / name; d.mkdir()
        for k, v in files.items(): (d / (k + '.tsv')).write_text(v, encoding='utf-8', newline='\n')
        return d

    def test_takes_the_splits_tables_and_the_next_splits(self):
        prof = self.folder('p1', game='name\tA game\n', shader_seen='key\tstage\n00000000000000bb\tvertex\n')
        split = self.folder('s1')
        self.assertIsNone(pack_android.selected_keys(prof), 'a selected set without a map is no selection')
        self.assertEqual(self.java('adopt', prof, split), 'adopt false', 'a split without a map gives nothing')
        (split / 'shader_map.tsv').write_text(ROWS, encoding='utf-8'); (split / 'shader_facts.tsv').write_text('# facts\n', encoding='utf-8')
        self.assertEqual(self.java('adopt', prof, split), 'adopt true')
        self.assertEqual((prof / 'shader_map.tsv').read_bytes(), (split / 'shader_map.tsv').read_bytes())
        self.assertTrue((prof / 'shader_facts.tsv').is_file() and (prof / 'shader_tables_adopted').is_file())
        (split / 'shader_map.tsv').write_text(ROWS + 'ps_0.bin\t0\tps\t00000000000000aa\t/x\n', encoding='utf-8'); (split / 'shader_facts.tsv').unlink()
        self.assertEqual(self.java('adopt', prof, split), 'adopt true', 'a dump of another version: its own tables')
        self.assertIn('00000000000000aa', (prof / 'shader_map.tsv').read_text(encoding='utf-8'))
        self.assertFalse((prof / 'shader_facts.tsv').is_file(), 'a table the new split lacks goes')

    def test_leaves_other_profiles_alone(self):
        split = self.folder('s2', shader_map=ROWS)
        own = self.folder('p2', game='name\tA game\n', shader_map='# its own\n')
        self.assertEqual(self.java('adopt', own, split), 'adopt false')
        self.assertEqual((own / 'shader_map.tsv').read_text(encoding='utf-8'), '# its own\n')
        gl = self.folder('p3', game='name\tA game\nshader_note\tno NVN shaders: it draws with OpenGL\n')
        self.assertEqual(self.java('adopt', gl, split), 'adopt false')
        self.assertFalse((gl / 'shader_map.tsv').exists())

    def test_a_version_the_tables_were_not_made_from(self):
        """A game that gained an update: its dump's tables take the place of the app's, which come back for a dump they were made from"""
        game = 'name\tA game\nbuild\tv0\t1.0\tmain=aa\nbuild\tv65536\t1.1\tmain=bb\nshader_versions\tv0\npackage\tv65536\n'
        prof = self.folder('p4', game=game, shader_map=ROWS, shader_facts='# own facts\n')
        same = self.folder('s4', shader_map='# another wording\n' + ROWS, shader_facts='# f\n')
        new = self.folder('s5', shader_map=ROWS + 'ps_0.bin\t0\tps\t00000000000000aa\t/x\n', shader_facts='# new facts\n', pso_pairs='# pairs\n')
        own = {f.name: f.read_bytes() for f in prof.iterdir()}
        now = lambda: {f.name: f.read_bytes() for f in prof.iterdir()}   # noqa: E731
        for split, version, why in ((same, 65536, 'the same shaders'), (new, 0, 'the version of the tables'), (new, 131072, 'a version the profile does not register')):
            self.assertEqual(self.java('adoptversion', prof, split, version), 'adopt false', why)
            self.assertEqual(now(), own, why)
        for split, version, why in ((new, 0, 'the version of the tables'), (same, 131072, 'the same shaders')):
            self.assertEqual(self.java('adoptversion', prof, split, version, 'anyway'), 'adopt false', why)
            self.assertEqual(now(), own, why)
        self.assertEqual(self.java('restore', prof), 'restore false')
        self.assertEqual(self.java('adoptversion', prof, new, 131072, 'anyway'), 'adopt true', 'Try anyway with a version the profile does not register')
        self.assertEqual((prof / 'shader_map.tsv').read_bytes(), (new / 'shader_map.tsv').read_bytes())
        self.assertEqual(self.java('restore', prof), 'restore true')
        self.assertEqual(now(), own)
        for _ in range(2):   # a Retry takes the split's again
            self.assertEqual(self.java('adoptversion', prof, new, 65536), 'adopt true')
            self.assertEqual((prof / 'shader_map.tsv').read_bytes(), (new / 'shader_map.tsv').read_bytes())
            self.assertEqual((prof / 'shader_facts.tsv').read_bytes(), b'# new facts\n')
        self.assertEqual(self.java('restore', prof), 'restore true')
        self.assertEqual(now(), own, 'every table as the app shipped it, and nothing left')
        for name, extra in (('p5', {'shader_seen': 'key\tstage\n'}), ('p6', {'shader_map': ROWS + 'x.bin\t0\tps\t00000000000000cc\t/glslc_capture/1\n'}), ('p7', {'game': game.replace('shader_versions\tv0\n', '')})):
            p = self.folder(name, **{**dict(game=game, shader_map=ROWS), **extra}); before = (p / 'shader_map.tsv').read_bytes()
            self.assertEqual(self.java('adoptversion', p, new, 65536), 'adopt false', name)
            self.assertEqual((p / 'shader_map.tsv').read_bytes(), before)

    def test_a_code_only_job_takes_only_a_library_the_pack_step_takes(self):
        """A pack Peanuts Native had begun (EA SPORTS FC 27, #4250, #4256): its library is of its build kit's tables, which the launcher takes and the pack step refuses.
        The answers here are pack_android.py's for the same folder"""
        tid, own, kit = '0100C49025D3E000', '1e2ff640f1cf', 'aaaabbbbcccc'
        pack = self.tmp / 'begun'; lib = pack / 'shaders/v-1'; lib.mkdir(parents=True)
        prof = self.folder('p8', shader_map=ROWS); g = types.SimpleNamespace(id=tid, dir=prof)
        head = lambda game, inputs: bytes(40) + game.encode().ljust(16, b'\0') + inputs.encode().ljust(16, b'\0') + bytes(200)   # noqa: E731
        (pack / 'pack.tsv').write_text('format\t1\n', encoding='utf-8'); (lib / pack_android.VK_LIB).write_bytes(head(tid, own))
        java = lambda inputs=own, *dump: self.java('takes', lib, tid, inputs, *dump) == 'takes true'   # noqa: E731
        def python():
            with mock.patch.object(pack_android.dmsh_chain, 'inputs', return_value=own):
                return pack_android.library_current(lib, g) or pack_android.library_from_dump(lib, g)
        for game, inputs, want in ((tid, own, True), (tid, kit, False), ('0100000000000001', own, False), (tid, '', False)):
            (lib / 'inputs.tsv').write_text(f'# a stamp\ngame\t{game}\ninputs\t{inputs}\n', encoding='utf-8')
            self.assertEqual((java(), bool(python())), (want, want), (game, inputs))
        (lib / 'inputs.tsv').write_text(f'game\t{tid}\ninputs\t{kit}\n', encoding='utf-8')
        with mock.patch.object(pack_android.dmsh_chain, 'inputs', return_value=own):
            why = pack_android.library_missing(lib, g)
        self.assertIn(kit, why); self.assertIn(own, why); self.assertIn('other shader tables', why)
        (pack / 'pack.tsv').write_text('format\t1\nshader_tables\tdump\n', encoding='utf-8')
        self.assertTrue(java(own, 'dump') and python(), "its own dump's tables")
        self.assertTrue(java('dump:' + tid) and java('unknown'), 'nothing to compare with')

    def test_the_shaders_of_addons_the_profile_does_not_know(self):
        """Xenoblade Chronicles 3 with its four add-ons: the split holds the profile's shaders and more, all from the add-ons' files, and they join the library"""
        game = 'name\tA game\nbuild\tv0\t1.0\tmain=aa\nshader_versions\tv0\n'
        row = lambda key, source: f'ps_0.bin\t0\tps\t{key}\t{source}\n'   # noqa: E731
        prof = self.folder('a1', game=game, shader_map=ROWS + row('00000000000000cc', '/y'))
        own = {f.name: f.read_bytes() for f in prof.iterdir()}
        hero = row('00000000000000aa', '/aoc/1/chr.ard#BNSH@0x0')
        self.assertEqual(self.java('addons', prof), 'addons true')
        for name, rows, why in (('b1', ROWS + row('00000000000000cc', '/y') + row('00000000000000dd', '/z') + hero, "a shader of the game's own files that the profile lacks"),
                                ('b2', ROWS + hero, "a shader of the profile's is missing"),
                                ('b3', ROWS, 'nothing more')):
            self.assertEqual(self.java('adoptversion', prof, self.folder(name, shader_map=rows), 0), 'adopt false', why)
            self.assertEqual({f.name: f.read_bytes() for f in prof.iterdir()}, own, why)
        split = self.folder('b4', shader_map=ROWS + row('00000000000000cc', '/y') + hero + row('00000000000000ee', '/ue_shaders/aoc/2/S.ushaderbytecode#UE0'))
        self.assertEqual(self.java('holds', prof, split), 'holds false')
        self.assertEqual(self.java('adoptversion', prof, split, 0), 'adopt true')
        self.assertEqual((prof / 'shader_map.tsv').read_bytes(), (split / 'shader_map.tsv').read_bytes())
        self.assertEqual(self.java('holds', prof, split), 'holds true', 'the job goes on with them')
        self.assertEqual(self.java('restore', prof), 'restore true')
        self.assertEqual({f.name: f.read_bytes() for f in prof.iterdir()}, own, 'the next dump, without the add-ons')
        (prof / 'shader_optional.tsv').write_text('00000000000000cc\tnot in every dump\n', encoding='utf-8')
        self.assertEqual(self.java('adoptversion', prof, self.tmp / 'b2', 0), 'adopt true', 'the missing one is optional')
        for name, files in (('c1', {'shader_map': ROWS + hero}), ('c2', {'shader_map': ROWS, 'shader_seen': 'key\tstage\n'}),
                            ('c3', {'shader_map': ROWS + row('00000000000000cc', '/glslc_capture/1')})):
            self.assertEqual(self.java('addons', self.folder(name, game=game, **files)), 'addons false', name)

    def test_the_programs_a_start_compiled_that_the_map_does_not_name(self):
        """A.O.T. 2 (#7661, #7550): 7 run-time rows taken from another game of its engine, and 25 programs saved by the phone; its glslc_keep_all row takes them all"""
        game = 'name\tA game\nbuild\tv0\t1.0\tmain=aa\nshader_versions\tv0\n'
        row = lambda key, source: f'ps_0.bin\t0\tps\t{key}\t{source}\n'   # noqa: E731
        made, other = row('00000000000000c1', '/glslc_capture/1.glslc#GLSLC@0x0'), row('00000000000000c2', '/glslc_capture/2.glslc#GLSLC@0x0')
        more = row('00000000000000c3', '/glslc_capture/3.glslc#GLSLC@0x0')
        keep = self.folder('k1', game=game + 'glslc_keep_all\t1\t25\n', shader_map=ROWS + row('00000000000000cc', '/y') + made + other)
        plain = self.folder('k2', game=game, shader_map=(keep / 'shader_map.tsv').read_text(encoding='utf-8'))
        now = lambda p: {f.name: f.read_bytes() for f in p.iterdir()}   # noqa: E731
        own = now(keep)
        full = self.folder('k3', shader_map=ROWS + row('00000000000000cc', '/y') + made + more)
        lacks = self.folder('k4', shader_map=ROWS + made + more)
        for split, why in ((self.folder('k5', shader_map=ROWS + row('00000000000000cc', '/y')), 'the first run, before the start'), (self.folder('k6', shader_map=ROWS + row('00000000000000cc', '/y') + made), 'nothing the map lacks'),
                           (self.folder('k7', shader_map=ROWS + row('00000000000000cc', '/y') + more + row('00000000000000dd', '/z')), 'a shader of the files the map lacks'), (lacks, 'a shader of the files is missing, without Try anyway')):
            self.assertEqual(self.java('adoptversion', keep, split, 0), 'adopt false', why)
            self.assertEqual(now(keep), own, why)
        self.assertEqual(self.java('adoptversion', plain, full, 0), 'adopt false', 'a profile that does not ask')
        for split, extra in ((full, ()), (lacks, ('anyway',))):
            self.assertEqual(self.java('adoptversion', keep, split, 0, *extra), 'adopt true')
            self.assertEqual((keep / 'shader_map.tsv').read_bytes(), (split / 'shader_map.tsv').read_bytes())
            self.assertEqual(self.java('holds', keep, split), 'holds true', 'the job goes on with them')
            self.assertEqual(self.java('restore', keep), 'restore true')
            self.assertEqual(now(keep), own)


class Library(unittest.TestCase):
    def test_the_pack_step_takes_a_library_of_the_dumps_tables(self):
        """pack_android.py library_from_dump, from_dump_tables: a job that only redoes the code finds the app's tables, not those its library was made from; the pack says it"""
        with tempfile.TemporaryDirectory(prefix='fromdump_') as t, mock.patch.object(pack_android, 'library_current') as current:
            pack, prof = Path(t) / 'pack', Path(t) / 'prof'; lib = pack / 'shaders/v-1'; lib.mkdir(parents=True); prof.mkdir()
            g = types.SimpleNamespace(id='0100000000000000', dir=prof)
            stamp, tsv = lib / 'inputs.tsv', pack / 'pack.tsv'
            self.assertFalse(pack_android.library_from_dump(lib, g), 'no library')
            (lib / pack_android.VK_LIB).write_bytes(b'x'); stamp.write_text(f'game\t{g.id}\ninputs\tabcd\n', encoding='utf-8'); (prof / 'shader_map.tsv').write_text(ROWS, encoding='utf-8')
            self.assertFalse(pack_android.library_from_dump(lib, g), 'the pack does not say it')
            tsv.write_text('format\t1\n', encoding='utf-8')
            current.return_value = True
            self.assertFalse(pack_android.from_dump_tables(lib, g), "the app's own tables")
            (prof / 'shader_tables_adopted').write_text('x', encoding='utf-8'); (prof / 'shader_tables_shipped').mkdir()
            self.assertTrue(pack_android.from_dump_tables(lib, g), "the dump's are in their place")
            tsv.write_text('format\t1\nshader_tables\tdump\n', encoding='utf-8')
            shutil.rmtree(prof / 'shader_tables_shipped'); (prof / 'shader_tables_adopted').unlink()
            current.return_value = False   # after an app update: the shipped tables, the older library
            self.assertTrue(pack_android.library_from_dump(lib, g)); self.assertTrue(pack_android.from_dump_tables(lib, g))
            stamp.write_text('game\t0100000000000001\ninputs\tabcd\n', encoding='utf-8')
            self.assertFalse(pack_android.library_from_dump(lib, g), "another game's library")
            stamp.write_text(f'game\t{g.id}\ninputs\tabcd\n', encoding='utf-8'); (prof / 'shader_map.tsv').unlink()
            self.assertTrue(pack_android.library_from_dump(lib, g), 'a profile without tables'); self.assertFalse(pack_android.from_dump_tables(lib, g))

    def test_a_profile_without_tables_that_holds_an_earlier_dumps(self):
        """The profile ships no shader table and has those of the last dump prepared: a pack of another dump is still taken when only its code is redone"""
        with tempfile.TemporaryDirectory(prefix='adopted_') as t:
            pack, prof = Path(t) / 'pack', Path(t) / 'prof'; lib = pack / 'shaders/v-1'; lib.mkdir(parents=True); prof.mkdir()
            g = types.SimpleNamespace(id='0100000000000000', dir=prof)
            (lib / pack_android.VK_LIB).write_bytes(b'x'); (lib / 'inputs.tsv').write_text(f'game\t{g.id}\ninputs\tabcd\n', encoding='utf-8')
            (prof / 'shader_map.tsv').write_text(ROWS, encoding='utf-8'); (prof / 'shader_tables_adopted').write_text('x', encoding='utf-8')
            self.assertFalse(pack_android.library_from_dump(lib, g), "a job's own library, not a pack's")
            (pack / 'pack.tsv').write_text('format\t1\n', encoding='utf-8')
            self.assertTrue(pack_android.library_from_dump(lib, g))
            (prof / 'shader_tables_shipped').mkdir()
            self.assertFalse(pack_android.library_from_dump(lib, g), 'the profile has tables of its own')

    def test_the_pack_step_says_what_is_missing(self):
        with tempfile.TemporaryDirectory(prefix='why_') as t:
            g = types.SimpleNamespace(id='0100000000000000', dir=Path(t)); lib = Path(t) / 'v-1'
            self.assertIn('no shader library in', pack_android.library_missing(lib, g))
            lib.mkdir(); (lib / pack_android.VK_LIB).write_bytes(b'x'); (lib / 'inputs.tsv').write_text('game\t0100000000000001\ninputs\tabcd\n', encoding='utf-8')
            self.assertIn('is of 0100000000000001, not of 0100000000000000', pack_android.library_missing(lib, g))
        self.assertNotIn('does not build one yet', (REPO / 'scripts/pack_android.py').read_text(encoding='utf-8'))


class Sources(unittest.TestCase):
    def test_a_job_makes_its_own_library_when_the_packs_would_be_refused(self):
        job = (PACK_SERVICE.parent / 'Job.java').read_text(encoding='utf-8')
        self.assertIn('BuildConfig.NX_DMSH_VK_CHAIN) && !refusedLibrary();', job.split('java.util.List<String> dropMissing()', 1)[1].split('Outputs.redo(', 1)[0])
        rule = job.split('boolean refusedLibrary() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('if (o.optString("shader_cache", "").isEmpty()', rule, "never the job's own library: it would be made again and again")
        self.assertIn('ShaderLibs.packerTakes(', rule)
        said = PACK_SERVICE.read_text(encoding='utf-8').split('private List<String> dropMissing(', 1)[1]
        self.assertLess(said.index('j.refusedLibrary()'), said.index('j.dropMissing()'))
        self.assertNotIn('packerTakes', (JAVA / 'Pack.java').read_text(encoding='utf-8'), 'the launcher asks no finished game for its shaders again')

    def test_the_apps_tables_come_back_before_any_step(self):
        src = PACK_SERVICE.read_text(encoding='utf-8')
        at = src.index('ShaderLibs.restoreShipped(')
        self.assertLess(at, src.index('while ((i = nextStep(j)) >= 0)'))
        self.assertLess(src.rindex('PackNative.game(j.titleId());   // 3DECKER-NX: its tables', 0, at), at)

    def test_the_launcher_knows_a_pack_of_the_dumps_tables(self):
        self.assertIn('fromDumpTables(dir, titleId)', (JAVA / 'Pack.java').read_text(encoding='utf-8'))
        prepare = (RUNTIME.parent / 'Prepare.java').read_text(encoding='utf-8')
        self.assertLess(prepare.index('Upstream.packFromDumpTables(pack, titleId)'), prepare.index('RuntimeShaderMap.matchesBuild('))

    def test_adopted_before_the_comparison_also_with_try_anyway(self):
        src = PACK_SERVICE.read_text(encoding='utf-8')
        at = src.index('ShaderLibs.adoptSplitTables(')
        self.assertLess(src.index('String empty = emptySplit(j, split);'), at, 'a split that read no shader gives no tables')
        self.assertLess(at, src.index('j.tryAnyway() ? null : splitMatchesProfile(j, split)'))

    def test_the_inputs_prefix_is_one(self):
        prefix = re.search(r'FROM_DUMP = "([^"]+)"', (JAVA / 'ShaderLibs.java').read_text(encoding='utf-8')).group(1)
        self.assertIn(f"return '{prefix}' + game", (REPO / 'android/app/build.gradle').read_text(encoding='utf-8'))
        self.assertIn('inputs.startsWith(ShaderLibs.FROM_DUMP)', (JAVA / 'Pack.java').read_text(encoding='utf-8'))

    def test_no_map_in_the_apk_is_no_damaged_app(self):
        src = RUNTIME.read_text(encoding='utf-8')
        self.assertLess(src.index('if (profile) return keys;'), src.index("list for this game is missing"))


if __name__ == '__main__':
    unittest.main()
