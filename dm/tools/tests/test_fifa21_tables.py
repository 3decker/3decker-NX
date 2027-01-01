"""3DECKER-NX: FIFA 21 (01000A001171A000) had a shader table of another reader, with one compute shader's key wrong (sh_irradiance_prefilter.cs: 475a93fe921d85fa for
3d0b2d91c6de51fc), so Prepare stopped and Try anyway left out the shader that lights the players. Now it ships no map, only
the vertex and pixel pairs, which the step "Preparing shaders" reads and which never had that key. The app's own Java: a pack made before plays as it
is and is offered the update, a pack made since is not, and a new Prepare takes the shaders of the player's own file. Skipped without a JDK."""
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev'
GAME, SAME_ROWS = '01000A001171A000', '0100216014472000'   # FIFA 22's files have the same 386 shaders at the same places
WRONG, RIGHT = '475a93fe921d85fa', '3d0b2d91c6de51fc'
UPSTREAM = ('Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Nup', 'Lz4b', 'Nsp', 'Zstd', 'Profile', 'ShaderLibs')
RUNNER = r'''package dev.nxnative.android;
import java.io.File;
import java.io.FileInputStream;
import dev.peanuts.build.PackNote;
import dev.peanuts.build.ProfilePairs;
import dev.peanuts.build.RuntimeShaderMap;
public final class Fifa21Test {
    public static void main(String[] a) throws Exception {
        File one = new File(a[1]);
        switch (a[0]) {
            case "pack": {   // pack <dir> <title ID> <made by>  ->  "<problem or none> <offered>"
                String why = Pack.libraryProblem(one, a[2]);
                System.out.println((why == null ? "none" : why) + " " + PackNote.shadersBefore(one, Profile.of(a[2]).remakeBefore, a[3], false));
                break;
            }
            case "prepare": {   // prepare <profile dir> <split dir>: PackService's order  ->  "<adopted> <goes on>"
                File split = new File(a[2]), want = new File(one, "shader_map.tsv"), have = new File(split, "shader_map.tsv");
                boolean took = ShaderLibs.adoptSplitTables(one, split);
                boolean ok = ShaderLibs.sameRows(want, have) || ShaderLibs.sameKeys(want, have) || ShaderLibs.absentOptional(one, have, 0) != null || RuntimeShaderMap.missingRuntime(want, have, true) != null;
                System.out.println(took + " " + ok);
                break;
            }
            case "pairs":   // pairs <tools.zip> <title ID>: the preparing step's list, as the launcher makes it  ->  its bytes in hexadecimal
                try (FileInputStream in = new FileInputStream(one)) { System.out.println(new java.math.BigInteger(1, ProfilePairs.fromStream(in, a[2])).toString(16)); }
                break;
            default: throw new IllegalArgumentException(a[0]);
        }
    }
}
'''


def row(name):
    return next((l.split('\t')[1].strip() for l in (REPO / 'dm/games' / GAME / 'game.tsv').read_text(encoding='utf-8').splitlines() if l.startswith(name + '\t')), '')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Fifa21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='fifa21_'))
        # the row build.gradle writes (shaderInputsOf, remakeBeforeOf): 60 columns, "dump:" for a profile without tables
        own = (REPO / 'dm/games' / GAME / 'shader_map.tsv').is_file()
        cells = [GAME, row('name'), '0', 'abcdef012345' if own else 'dump:' + GAME, '0 main=aa'] + [''] * 54 + [row('remake_before')]
        (cls.tmp / 'BuildConfig.java').write_text('package dev.nxnative.android;\npublic final class BuildConfig {\n    public static final String NX_PROFILES = "'
                                                  + '\\t'.join(cells) + '", NX_DMSH_VK_CHAIN = "c0ffee000001", NX_DMSH_VK_ABI = "abc123abc123", NX_DMSH_VK_ABI_COMPAT = "";\n}\n', encoding='utf-8')
        (cls.tmp / 'Fifa21Test.java').write_text(RUNNER, encoding='utf-8')
        files = [SRC / f'nxnative/android/{n}.java' for n in (*UPSTREAM, 'PackedTable', 'PackedPairs')] + [SRC / f'peanuts/build/{n}.java' for n in ('PackNote', 'ProfilePairs', 'RuntimeShaderMap')] + [SRC / 'peanuts/CompanionFile.java']
        r = javarun.run(['javac', '-d', str(cls.tmp / 'classes'), *map(str, files), str(cls.tmp / 'BuildConfig.java'), str(cls.tmp / 'Fifa21Test.java')], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.Fifa21Test', *map(str, a)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def pack(self, name, game):
        d = self.tmp / name; lib = d / 'shaders/v-c0ffee000001'; lib.mkdir(parents=True)
        (d / 'pack.tsv').write_text(f'format\t1\ntarget\tandroid\ntitle_id\t{GAME}\nname\tx\nversion\t0\nromfs\tromfs\nmodules\tmain\nbuild\tmain=aa\n', encoding='utf-8')
        head = bytearray(256); head[0:4] = b'MSVK'; head[4] = 1
        (lib / 'dmsh_vk.lib').write_bytes(head); (lib / 'inputs.tsv').write_text(f'game\t{game}\ninputs\tabcdef012345\n', encoding='utf-8')
        return d

    def split(self, name, key):
        """What the split finds: FIFA 22's rows, with this key for the one that bakes the lighting"""
        d = self.tmp / name; d.mkdir()
        text = (REPO / 'dm/games' / SAME_ROWS / 'shader_map.tsv').read_text(encoding='utf-8')
        self.assertEqual(text.count(RIGHT), 1)
        (d / 'shader_map.tsv').write_text(text.replace(RIGHT, key), encoding='utf-8', newline='\n')
        return d

    def test_a_pack_made_before_plays_and_is_offered_the_update(self):
        old = self.pack('old', GAME)
        for made, offered in (('app 1.9.3', 'true'), ('app 2.1.1', 'true'), ('app 2.1.6', 'true'), ('app 2.1.7', 'false'), ('app 2.1.10', 'false')):
            self.assertEqual(self.java('pack', old, GAME, made), 'none ' + offered, made)
        self.assertNotIn('none', self.java('pack', self.pack('other', '0100000000000001'), GAME, 'app 2.1.1'), "another game's library")

    def test_a_new_prepare_takes_the_files_own_shaders(self):
        found = self.split('found', RIGHT)
        prof = self.tmp / 'profile'; shutil.copytree(REPO / 'dm/games' / GAME, prof)
        self.assertEqual(self.java('prepare', prof, found), 'true true')
        keys = (prof / 'shader_map.tsv').read_text(encoding='utf-8')
        self.assertIn(RIGHT, keys); self.assertNotIn(WRONG, keys)

    def test_the_preparing_step_keeps_its_pairs(self):
        table = REPO / 'dm/games' / GAME / 'shader_pairs.tsv'
        pairs = [l.split() for l in table.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
        keys = {l.split('\t')[3] for l in (REPO / 'dm/games' / SAME_ROWS / 'shader_map.tsv').read_text(encoding='utf-8').splitlines() if l.count('\t') > 3}
        self.assertEqual(len(pairs), 187)
        self.assertLessEqual({k for p in pairs for k in p}, keys - {RIGHT}, 'each is a shader of the file, and none the corrected one')
        # tools.zip as the build makes it: the tables packed
        plain, packed = self.tmp / 'plain.zip', self.tmp / 'tools.zip'
        with zipfile.ZipFile(plain, 'w') as z:
            for f in sorted((REPO / 'dm/games' / GAME).iterdir()): z.write(f, f'dm/games/{GAME}/{f.name}')
        subprocess.run([sys.executable, str(REPO / 'tools/pc-prep/packed_table.py'), 'zip', str(plain), str(packed)], check=True, capture_output=True)
        self.assertEqual(self.java('pairs', packed, GAME), ''.join(v + p for v, p in pairs).lstrip('0'))

    def test_the_old_table_stopped_it(self):
        prof = self.split('was', WRONG); shutil.copy(REPO / 'dm/games' / GAME / 'game.tsv', prof)
        self.assertEqual(self.java('prepare', prof, self.split('found2', RIGHT)), 'false false')


if __name__ == '__main__':
    unittest.main()
