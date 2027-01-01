"""3DECKER-NX: Life is Strange Remastered (0100DC301186A000) had a shader table made from pakchunk0 alone, and a dump of 1.0.0 was split by the files that table names: pakchunk1
(5.7 GB) was never opened, and players' logs asked for shaders the pack lacks. Now it ships no map, only the vertex and pixel pairs for the step "Preparing shaders": the split
reads every file. The app's own Java: a pack made before plays as it is and is offered the update, a pack made since is not, and a new Prepare takes the shaders of the player's own
file. Skipped without a JDK."""
import os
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
GAME = '0100DC301186A000'
PAKS = 'LIS/Content/Paks/pakchunk%d-Switch.pak'
ONLY_IN_1 = '00000000000000a1'   # stands for a shader of pakchunk1, the file the old list never named
UPSTREAM = ('Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Nup', 'Lz4b', 'Nsp', 'Zstd', 'Profile', 'ShaderLibs')
RUNNER = r'''package dev.nxnative.android;
import java.io.File;
import java.io.FileInputStream;
import dev.peanuts.build.PackNote;
import dev.peanuts.build.ProfilePairs;
import dev.peanuts.build.RuntimeShaderMap;
public final class LifeIsStrangeTest {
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
class LifeIsStrange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='lis_'))
        # the row build.gradle writes (shaderInputsOf, remakeBeforeOf): 60 columns, "dump:" for a profile without tables
        own = (REPO / 'dm/games' / GAME / 'shader_map.tsv').is_file()
        cells = [GAME, row('name'), '0', 'abcdef012345' if own else 'dump:' + GAME, '0 main=aa'] + [''] * 54 + [row('remake_before')]
        (cls.tmp / 'BuildConfig.java').write_text('package dev.nxnative.android;\npublic final class BuildConfig {\n    public static final String NX_PROFILES = "'
                                                  + '\\t'.join(cells) + '", NX_DMSH_VK_CHAIN = "c0ffee000001", NX_DMSH_VK_ABI = "abc123abc123", NX_DMSH_VK_ABI_COMPAT = "";\n}\n', encoding='utf-8')
        (cls.tmp / 'LifeIsStrangeTest.java').write_text(RUNNER, encoding='utf-8')
        files = [SRC / f'nxnative/android/{n}.java' for n in (*UPSTREAM, 'PackedTable', 'PackedPairs')] + [SRC / f'peanuts/build/{n}.java' for n in ('PackNote', 'ProfilePairs', 'RuntimeShaderMap')] + [SRC / 'peanuts/CompanionFile.java']
        r = javarun.run(['javac', '-d', str(cls.tmp / 'classes'), *map(str, files), str(cls.tmp / 'BuildConfig.java'), str(cls.tmp / 'LifeIsStrangeTest.java')], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.LifeIsStrangeTest', *map(str, a)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def pack(self, name, game):
        d = self.tmp / name; lib = d / 'shaders/v-c0ffee000001'; lib.mkdir(parents=True)
        (d / 'pack.tsv').write_text(f'format\t1\ntarget\tandroid\ntitle_id\t{GAME}\nname\tx\nversion\t0\nromfs\tromfs\nmodules\tmain\nbuild\tmain=aa\n', encoding='utf-8')
        head = bytearray(256); head[0:4] = b'MSVK'; head[4] = 1
        (lib / 'dmsh_vk.lib').write_bytes(head); (lib / 'inputs.tsv').write_text(f'game\t{game}\ninputs\tabcdef012345\n', encoding='utf-8')
        return d

    def pairs(self):
        return [l.split() for l in (REPO / 'dm/games' / GAME / 'shader_pairs.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]

    def split(self, name, extra=()):
        """What the split finds: the pairs' shaders in pakchunk0, and these in pakchunk1"""
        d = self.tmp / name; d.mkdir()
        keys = sorted({k for p in self.pairs() for k in p})
        rows = [f'/{PAKS % 0}/x{i}\t0\tpixel\t{k}\tgame' for i, k in enumerate(keys)] + [f'/{PAKS % 1}/y\t0\tpixel\t{k}\tgame' for k in extra]
        (d / 'shader_map.tsv').write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
        return d

    def test_every_file_is_read(self):
        code = f"import shader_split as s; print(s.profile_files({{{PAKS % 0!r}: '', {PAKS % 1!r}: ''}}, []))"
        r = subprocess.run([sys.executable, '-c', code], cwd=REPO / 'dm/gfx/tools', env={**os.environ, 'DM_GAME': GAME, 'DM_SPLIT_TARGETED': '1'}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "(None, 'the profile has no shader_map.tsv')")
        self.assertEqual(row('shader_versions'), '', 'there are no tables it could speak of')

    def test_a_pack_made_before_plays_and_is_offered_the_update(self):
        old = self.pack('old', GAME)
        for made, offered in (('app 2.0.2', 'true'), ('app 2.1.6', 'true'), ('app 2.1.7', 'false'), ('app 2.1.10', 'false')):
            self.assertEqual(self.java('pack', old, GAME, made), 'none ' + offered, made)
        self.assertNotIn('none', self.java('pack', self.pack('other', '0100000000000001'), GAME, 'app 2.1.1'), "another game's library")

    def test_a_new_prepare_takes_the_files_own_shaders(self):
        prof = self.tmp / 'profile'; shutil.copytree(REPO / 'dm/games' / GAME, prof)
        self.assertEqual(self.java('prepare', prof, self.split('found', [ONLY_IN_1])), 'true true')
        self.assertIn(ONLY_IN_1, (prof / 'shader_map.tsv').read_text(encoding='utf-8'))

    def test_the_preparing_step_keeps_its_pairs(self):
        pairs = self.pairs()
        self.assertEqual(len(pairs), 1700)
        plain, packed = self.tmp / 'plain.zip', self.tmp / 'tools.zip'   # tools.zip as the build makes it: the tables packed
        with zipfile.ZipFile(plain, 'w') as z:
            for f in sorted((REPO / 'dm/games' / GAME).iterdir()): z.write(f, f'dm/games/{GAME}/{f.name}')
        subprocess.run([sys.executable, str(REPO / 'tools/pc-prep/packed_table.py'), 'zip', str(plain), str(packed)], check=True, capture_output=True)
        self.assertEqual(self.java('pairs', packed, GAME), ''.join(v + p for v, p in pairs).lstrip('0'))


if __name__ == '__main__':
    unittest.main()
