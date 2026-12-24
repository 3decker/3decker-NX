"""3DECKER-NX: a listed Switch 1 profile that ships no shader table (nxnative's newer ones) takes the tables of the dump's own split at Prepare
(ShaderLibs.adoptSplitTables, as the Switch 2 side does since 6814746d2), and its library is current by the game its stamp names (Pack.libraryProblem, the
"dump:" inputs build.gradle writes for such a profile). A profile with its own map, and one whose game has no NVN shaders, stay as they are."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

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


class Sources(unittest.TestCase):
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
