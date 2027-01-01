"""3DECKER-NX: what the phone unpacks of the APK's tools.zip (ToolsUnpack.java): the shared tools and small files at once, a game's tables when it is prepared."""
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
sys.path.append(str(REPO / 'tools/pc-prep'))
import javarun  # noqa: E402
import packed_table  # noqa: E402

ONDEVICE = 'android/app/src/ondevice/java/dev/nxnative/android'
SRC = [REPO / ONDEVICE / 'ToolsUnpack.java', *(REPO / 'android/app/src/main/java/dev/nxnative/android' / n for n in ('PackedTable.java', 'PackedPairs.java'))]
MAIN = '''package dev.nxnative.android;
import java.io.*;
import java.util.*;
/** <base> <python.zip> <tools.zip> then steps: tools:<name>, game:<name>:<title>, full:<bytes> (the next reads of tools.zip fail after so many bytes), threads:<name>:<t1,t2...> */
public final class ToolsUnpackMain {
    static int left = -1, opens;
    static InputStream open(File f) throws IOException {
        opens++;
        InputStream in = new BufferedInputStream(new FileInputStream(f));
        if (left < 0) return in;
        return new FilterInputStream(in) {
            int n = left;
            @Override public int read() throws IOException { byte[] b = new byte[1]; return read(b, 0, 1) < 0 ? -1 : b[0] & 255; }
            @Override public int read(byte[] b, int o, int k) throws IOException {
                if (n <= 0) throw new IOException("write failed: ENOSPC (No space left on device)");
                int r = super.read(b, o, Math.min(k, n)); n -= Math.max(r, 0); return r;
            }
        };
    }
    public static void main(String[] a) throws Exception {
        File base = new File(a[0]), py = new File(a[1]), zip = new File(a[2]);
        for (String s : Arrays.copyOfRange(a, 3, a.length)) {
            String[] c = s.split(":");
            opens = 0;
            long t0 = System.nanoTime();
            try {
                if (c[0].equals("full")) { left = Integer.parseInt(c[1]); continue; }
                if (c[0].equals("tools")) ToolsUnpack.tools(base, c[1], () -> { if (base.list().length > 0) System.out.println("old: " + String.join(" ", base.list())); return open(py); }, () -> open(zip));
                if (c[0].equals("game")) ToolsUnpack.game(new File(base, c[1]), c[2], () -> open(zip));
                if (c[0].equals("threads")) {
                    List<Thread> l = new ArrayList<>();
                    for (String t : c[2].split(",")) l.add(new Thread(() -> { try { ToolsUnpack.game(new File(base, c[1]), t, () -> open(zip)); } catch (IOException e) { System.out.println("error " + e.getMessage()); } }));
                    for (Thread t : l) t.start();
                    for (Thread t : l) t.join();
                }
                System.out.println(s + " ok " + opens);
            } catch (IOException e) { System.out.println(s + " error " + e.getMessage()); }
            System.err.println(s + " " + (System.nanoTime() - t0) / 1000000 + " ms");
        }
    }
}
'''
MAP = 'package\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'vs_a.bin\t{i}\tvertex\t{i * 7919:016x}\t/Data/{i}\n' for i in range(3000))

PAIRS = '# vertex\tpixel\n' + ''.join(f'{i * 7919:016x}\t{(i * 31 % 3000) * 7919:016x}\n' for i in range(3000))


def files():
    """tools.zip: two games with tables, one without a map (its tables come from the player's files), one with tables a folder deeper"""
    out = {'scripts/pack_android.py': 'x', 'dm/tools/shader_map.tsv': 'a tool\'s own', 'dm/games/game.py': 'x', 'dm/games/D/prewarm/game.tsv': 'early'}
    for g in 'ABCD':
        out |= {f'dm/games/{g}/game.tsv': f'title_id\t{g}\n', f'dm/games/{g}/patches.tsv': 'p', f'dm/games/{g}/shader_optional.tsv': 'o'}
        if g != 'C': out |= {f'dm/games/{g}/shader_map.tsv': MAP + g, f'dm/games/{g}/shader_pairs.tsv': PAIRS + g, f'dm/games/{g}/pso_manifest.tsv': g}
    out['dm/games/D/build_tables/ab/shader_map.tsv'] = MAP
    return {n: t.encode() for n, t in out.items()}


def table(n): return bool(re.fullmatch(r'dm/games/\w+/(.*/)?(shader_map|shader_pairs|pso_manifest)\.tsv', n))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ToolsUnpack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(prefix='tools_unpack_'); cls.addClassCleanup(t.cleanup)
        cls.tmp = Path(t.name)
        (cls.tmp / 'ToolsUnpackMain.java').write_text(MAIN, encoding='utf-8')
        javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.tmp), *map(str, SRC), str(cls.tmp / 'ToolsUnpackMain.java')], check=True)
        cls.files = files()
        with zipfile.ZipFile(cls.tmp / 'python.zip', 'w') as z: z.writestr('lib/python3.14/os.py', 'x')
        with zipfile.ZipFile(cls.tmp / 'tools.zip', 'w', zipfile.ZIP_DEFLATED) as z:
            for n in packed_table.order(list(cls.files)):   # the APK's: maps and pairs packed, a map before its pairs
                b = cls.files[n]; m = n.rsplit('/', 1)[0] + '/shader_map.tsv'
                z.writestr(n, packed_table.pack(b) if n.startswith('dm/games/') and n == m else packed_table.pack_pairs(b, packed_table.map_keys(cls.files[m])) if n.endswith('_pairs.tsv') else b)

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(dir=self.tmp)) / 'pack'; self.base.mkdir()

    def java(self, *steps):
        r = javarun.run(['java', '-cp', str(self.tmp), 'dev.nxnative.android.ToolsUnpackMain', str(self.base), str(self.tmp / 'python.zip'), str(self.tmp / 'tools.zip'), *steps],
                        check=True, capture_output=True, text=True)
        return r.stdout.splitlines()

    def have(self, name='a1'):
        repo = self.base / name / 'repo'
        return {f.relative_to(repo).as_posix(): f.read_bytes() for f in repo.rglob('*') if f.is_file()}

    def want(self, *games):
        return {n: b for n, b in self.files.items() if not table(n) or n.split('/')[2] in games}

    def test_shared_files_first_then_each_game(self):
        self.assertEqual(self.java('tools:a1'), ['tools:a1 ok 2']); self.assertEqual(self.have(), self.want())
        self.assertEqual(self.java('tools:a1', 'game:a1:A', 'game:a1:A'), ['tools:a1 ok 0', 'game:a1:A ok 1', 'game:a1:A ok 0'], 'once each')
        self.assertEqual(self.have(), self.want('A'))
        self.java('game:a1:D', 'game:a1:B'); self.assertEqual(self.have(), self.want('A', 'B', 'D'))
        self.assertEqual(self.java('game:a1:0100', 'game:a1:C'), ['game:a1:0100 ok 1', 'game:a1:C ok 1'], 'a game without tables, or that this app does not have'); self.assertEqual(self.have(), self.want('A', 'B', 'D'))
        self.assertEqual(sorted(p.name for p in (self.base / 'a1/tables').iterdir()), ['0100', 'A', 'B', 'C', 'D'], 'nothing temporary is left')

    def test_the_old_version_goes_first(self):
        for d in ('b1/repo/dm', 'c0.tmp/repo', 'a1.tmp/repo'): (self.base / d).mkdir(parents=True); (self.base / d / 'x').write_text('old')
        self.assertEqual(self.java('tools:a1'), ['tools:a1 ok 2'], 'no "old:" line: nothing was left when the first zip opened')
        self.assertEqual([p.name for p in self.base.iterdir()], ['a1']); self.assertEqual(self.have(), self.want())

    def test_a_full_storage_leaves_nothing_and_the_next_try_works(self):
        size = (self.tmp / 'tools.zip').stat().st_size
        out = self.java(f'full:{size // 2}', 'tools:a1', 'full:-1', 'tools:a1', f'full:{size // 2}', 'game:a1:B')
        self.assertRegex(out[0], '^tools:a1 error .*No space left'); self.assertEqual(out[1], 'tools:a1 ok 2'); self.assertRegex(out[2], '^game:a1:B error .*No space left')
        self.assertEqual(self.have(), self.want(), 'no table of B without the others'); self.assertEqual(list((self.base / 'a1/tables').iterdir()), [])
        self.assertEqual(self.java('game:a1:B'), ['game:a1:B ok 1']); self.assertEqual(self.have(), self.want('B'))

    def test_a_stop_half_way(self):
        """Killed while the tables were being moved: one is in place and one is cut, without the mark: all are taken from the APK again"""
        self.java('tools:a1')
        g = self.base / 'a1/repo/dm/games/A'; (g / 'shader_pairs.tsv').write_text('cut'); (g / 'pso_manifest.tsv').write_bytes(self.files['dm/games/A/pso_manifest.tsv'])
        t = self.base / 'a1/tables/A.tmp/dm/games/A'; t.mkdir(parents=True); (t / 'shader_map.tsv').write_text('half')
        self.java('game:a1:A'); self.assertEqual(self.have(), self.want('A')); self.assertFalse((self.base / 'a1/tables/A.tmp').exists())

    def test_tables_from_the_players_files_stay(self):
        self.java('tools:a1', 'game:a1:C')
        g = self.base / 'a1/repo/dm/games/C'; (g / 'shader_map.tsv').write_text('the dump\'s'); (g / 'shader_tables_adopted').write_text('')
        self.assertEqual(self.java('tools:a1', 'game:a1:C'), ['tools:a1 ok 0', 'game:a1:C ok 0']); self.assertEqual((g / 'shader_map.tsv').read_text(), 'the dump\'s')

    def test_two_at_once(self):
        self.java('tools:a1')
        self.assertEqual(self.java('threads:a1:A,B,A,B,A,D'), ['threads:a1:A,B,A,B,A,D ok 3'], 'each game once'); self.assertEqual(self.have(), self.want('A', 'B', 'D'))


class Source(unittest.TestCase):
    def test_both_sides(self):
        self.assertEqual((REPO / 's2' / ONDEVICE / 'ToolsUnpack.java').read_text(encoding='utf-8'), SRC[0].read_text(encoding='utf-8'))

    def test_a_games_folder_is_asked_for(self):
        """No reader takes a game's folder from repo(): its tables may not be there, which reads as a profile without any"""
        for side in ('', 's2/'):
            for f in (REPO / side / 'android/app/src').glob('*/java/**/*.java'):
                if 'jvmtest' in f.parts: continue
                for l in f.read_text(encoding='utf-8').splitlines():
                    if re.search(r'PackNative\.repo\(\), "dm/games', l): self.assertIn('"/shader_first.tsv"', l, f'{f.name}: a small file, in the first unpack')
                    if 'PackNative.run0(' in l: self.assertIn('PackNative.game(g.titleId);', f.read_text(encoding='utf-8'), f.name)
            p = (REPO / side / ONDEVICE / 'PackEngine.java').read_text(encoding='utf-8')
            self.assertIn('if (title != null && !title.isEmpty()) game(title);', p)

    def test_the_small_files_have_no_table_the_packer_reads_of_every_game(self):
        """What is read of all games is game.tsv, patches.tsv and the code (game.py all_games, nso_match.py, rewrite_reuse.py): none of it waits"""
        names = set(re.findall(r'"([\w.]+)"', re.search(r'TABLES = .*?\);', SRC[0].read_text(encoding='utf-8'), re.S)[0]))
        self.assertIn('shader_map.tsv', names)
        self.assertFalse([n for n in names if n in ('game.tsv', 'patches.tsv', 'mods.tsv') or n.endswith('.py')])
        for side in ('', 's2/'):   # and a new big table is noticed: what stays for games not prepared is small
            left = sum(f.stat().st_size for f in (REPO / side / 'dm/games').glob('0*/*.tsv') if f.name not in names)
            self.assertLess(left, 12_000_000, f'{side}dm/games: a new large table? add it to ToolsUnpack.TABLES')


if __name__ == '__main__':
    unittest.main()
