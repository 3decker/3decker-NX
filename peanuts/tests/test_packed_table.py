"""3DECKER-NX: the shader maps packed in the APK (tools/pc-prep/packed_table.py) are the same bytes again on the phone (PackedTable.java) and on the PC."""
import hashlib
import os
import random
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
sys.path.append(str(REPO / 'tools/pc-prep'))
import javarun  # noqa: E402
import packed_table as pt  # noqa: E402

JAVA = 'java/dev/nxnative/android/'
SRC = REPO / 'android/app/src/main' / JAVA / 'PackedTable.java'
MAIN = '''package dev.nxnative.android;
import java.io.*;
import java.security.MessageDigest;
import java.util.zip.*;
/** Reads each table of a zip as PackNative.unzip does: name, SHA-256 of what came out, or the error */
public final class PackedTableMain {
    public static void main(String[] a) throws Exception {
        byte[] buf = new byte[1 << 16];
        long t0 = System.nanoTime(), all = 0;
        try (ZipInputStream z = new ZipInputStream(new BufferedInputStream(new FileInputStream(a[0])))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                if (!e.getName().endsWith("/shader_map.tsv")) continue;
                MessageDigest d = MessageDigest.getInstance("SHA-256");
                String said;
                try {
                    InputStream in = PackedTable.open(z, e.getName());
                    if (a.length > 1) { int b; while ((b = in.read()) >= 0) d.update((byte) b); }   // a byte at a time
                    else for (int n; (n = in.read(buf)) > 0; all += n) d.update(buf, 0, n);
                    if (in.read() != -1) throw new IOException("reads on after its end");
                    in.close();   // the zip stays open
                    StringBuilder s = new StringBuilder();
                    for (byte b : d.digest()) s.append(String.format("%02x", b));
                    said = s.toString();
                } catch (IOException x) { said = "error " + x.getMessage().replace('\\n', ' '); }
                System.out.println(e.getName() + "\\t" + said);
            }
        }
        System.err.println(all / 1000000 + " MB in " + (System.nanoTime() - t0) / 1000000 + " ms");
    }
}
'''

H = '# kind: evidence  a game → keys\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n'


def row(p, i, s, k, src, end='\n'): return f'{p}\t{i}\t{s}\t{k:016x}\t{src}{end}'


def odd():
    """Tables that are not of the usual shape, by a name for each"""
    a = row('vs_a.bin', 0, 'vertex', 1, '/Data/a#1') + row('ps_a.bin', 0, 'pixel', 2, '/Data/a#1') + row('vs_a.bin', 1, 'vertex', 2 ** 64 - 1, '/Data/a#12')
    rnd = random.Random(7)
    long = '/x' * 40000
    many = ''.join(row(f'vs_{i}.bin', 0, 'vertex', i, f'/é{i}') for i in range(300))   # more packages than the form has kinds
    out = {
        'empty': '', 'one newline': '\n', 'heading': H, 'usual': H + a, 'no final newline': H + a[:-1], 'CRLF': (H + a).replace('\n', '\r\n'), 'CR in a source': H + a.replace('#12', '\r#12'),
        'comment between rows': H + a + '# more\n' + row('vs_a.bin', 2, 'vertex', 5, '/Data/a#13') + '\n\n' + row('ps_a.bin', 1, 'pixel', 6, 'main'),
        'a number skipped': H + a + row('vs_a.bin', 5, 'vertex', 5, '/Data/a') + row('vs_a.bin', 2, 'vertex', 6, '/Data/a'), 'starts at 1': row('vs_a.bin', 1, 'vertex', 5, 'main'),
        'number with a zero': row('vs_a.bin', 0, 'vertex', 5, 'm') + 'vs_a.bin\t01\tvertex\t0000000000000005\tm\n',
        'capital key': 'vs_a.bin\t0\tvertex\t00000000000000AB\tm\n', 'short key': 'vs_a.bin\t0\tvertex\tab\tm\n', 'six columns': a[:-1] + '\textra\n' + a, 'four columns': 'vs_a.bin\t0\tvertex\t00000000000000ab\n',
        'empty source': row('vs_a.bin', 0, 'vertex', 5, '') + row('vs_a.bin', 1, 'vertex', 5, '') + row('vs_a.bin', 2, 'vertex', 5, 'x'), 'empty names': row('', 0, '', 5, 'x'),
        'two stages of a package': row('a.bin', 0, 'vertex', 5, 'x') + row('a.bin', 1, 'pixel', 5, 'x') + row('a.bin', 0, 'pixel', 5, 'x'),
        'long sources': row('a.bin', 0, 'vertex', 5, long[:65000]) + row('a.bin', 1, 'vertex', 5, long[:65535]) + row('a.bin', 2, 'vertex', 5, long[:65536]) + row('a.bin', 2, 'vertex', 5, long[:300] + 'é') + row('a.bin', 3, 'vertex', 5, long[:300] + 'è'),
        'long name': row('p' * 255, 0, 'vertex', 5, 'x') + row('p' * 256, 0, 'vertex', 5, 'x'), 'many packages': many,
        'many rows': ''.join(row('a.bin', i, 'vertex', rnd.getrandbits(64), f'/f{i // 7}/' + 'q' * rnd.randrange(300)) for i in range(pt.ROWS * 2 + 5)),
        'a long comment': H + '#' * (pt.TEXT + 9) + '\n' + a,
    }
    out = {k: v.encode() for k, v in out.items()}
    out['not UTF-8'] = b'vs_a.bin\t0\tvertex\t0000000000000005\t\xff\xfe\x00\n\x00\x93'
    return out


class PackedTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(prefix='packed_table_'); cls.addClassCleanup(t.cleanup)
        cls.tmp = Path(t.name)
        cls.java = bool(shutil.which('javac') and shutil.which('java'))
        if cls.java:
            (cls.tmp / 'PackedTableMain.java').write_text(MAIN, encoding='utf-8')
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.tmp), str(SRC), str(cls.tmp / 'PackedTableMain.java')], check=True)

    def read_java(self, tables, *mode):
        z = self.tmp / 'tables.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as o:
            for i, b in enumerate(tables): o.writestr(f'dm/games/{i}/shader_map.tsv', b)
        r = javarun.run(['java', '-Xmx48m', '-cp', str(self.tmp), 'dev.nxnative.android.PackedTableMain', str(z), *mode], check=True, capture_output=True, text=True)
        return [l.split('\t')[1] for l in r.stdout.splitlines()]

    def same(self, tables, *mode):
        """name → bytes: packed and unpacked by both readers; the plain text goes through both as it is"""
        packed = [pt.pack(b) for b in tables.values()]
        for (n, b), p in zip(tables.items(), packed):
            self.assertTrue(pt.is_packed(p)); self.assertEqual(pt.unpack(p), b, n); self.assertEqual(pt.plain(b), b, n)
        if not self.java: self.skipTest('no JDK')
        want = [hashlib.sha256(b).hexdigest() for b in tables.values()]
        for form in (packed, list(tables.values())):
            for n, got, w in zip(tables, self.read_java(form, *mode), want, strict=True): self.assertEqual(got, w, n)

    def test_odd_tables(self):
        self.same(odd())

    def test_a_byte_at_a_time(self):
        self.same({k: v for k, v in odd().items() if len(v) < 100000}, 'bytes')

    def test_shipped_maps(self):
        """Every 20th map by size, the small half of them all, or all with NX_ALL_TABLES=1"""
        maps = sorted([*(REPO / 'dm/games').glob('*/shader_map.tsv'), *(REPO / 's2/dm/games').rglob('shader_map.tsv')], key=lambda f: (f.stat().st_size, str(f)))
        self.assertGreater(len(maps), 400)
        if not os.environ.get('NX_ALL_TABLES'): maps = [f for f in maps[::20] if f.stat().st_size < 12_000_000]
        for at in range(0, len(maps), 40): self.same({str(f.relative_to(REPO)): f.read_bytes() for f in maps[at:at + 40]})

    def test_most_rows_fit(self):
        """The gain: a usual map's rows are all 'R' rows, and it takes well under two thirds of what it took in the zip"""
        import zlib
        b = (REPO / 'dm/games/01006B601380E000/shader_map.tsv').read_bytes()
        self.assertLess(len(zlib.compress(pt.pack(b), 9)), 0.6 * len(zlib.compress(b, 9)))

    def test_damage_is_an_error_that_names_the_table(self):
        good = pt.pack(odd()['comment between rows'])
        bad = {'cut': good[:-1], 'cut early': good[:30], 'longer': good + b'x', 'another version': good[:4] + b'\x02' + good[5:], 'a huge block': good[:good.index(b'L', 45)] + b'L\xff\xff\xff\xff'}
        for i in range(5, len(good)):   # every byte of it changed, one at a time
            bad[f'byte {i}'] = good[:i] + bytes([good[i] ^ 1]) + good[i + 1:]
        for n, b in bad.items():
            with self.assertRaises(pt.Damaged, msg=n) as e: pt.unpack(b, 'dm/games/X/shader_map.tsv')
            self.assertIn('dm/games/X/shader_map.tsv', str(e.exception))
        if not self.java: self.skipTest('no JDK')
        for i, (n, got) in enumerate(zip(bad, self.read_java(list(bad.values())), strict=True)):
            self.assertRegex(got, rf"^error The app's list for this game is damaged\. .*dm/games/{i}/shader_map\.tsv: ", n)

    def test_a_tool_that_does_not_know_the_form_stops(self):
        """An older pc-prep with a newer APK reads the map as text: an error, not a profile without a map"""
        with self.assertRaises(UnicodeDecodeError): pt.pack(H.encode()).decode('utf-8')

    def test_zip(self):
        src, dst = self.tmp / 'a.zip', self.tmp / 'b.zip'
        tables = odd()
        with zipfile.ZipFile(src, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('dm/', '')
            for i, b in enumerate(tables.values()): z.writestr(f'dm/games/{i}/' + ('build_tables/ab/' if i == 3 else '') + 'shader_map.tsv', b); z.writestr(f'dm/games/{i}/game.tsv', f'title_id\t{i}\n')
            z.writestr('dm/tools/shader_map.tsv', 'not a profile\'s')
        r = javarun.subprocess.run([sys.executable, '-I', '-X', 'utf8', str(REPO / 'tools/pc-prep/packed_table.py'), 'zip', str(src), str(dst)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
            self.assertEqual(a.namelist(), b.namelist())
            for n in a.namelist():
                self.assertEqual(pt.is_packed(b.read(n)), n.startswith('dm/games/') and n.endswith('/shader_map.tsv'), n)
                self.assertEqual(pt.plain(b.read(n)), a.read(n), n)
            b.extractall(self.tmp / 'repo')
        self.assertEqual(pt.unpack_tree(self.tmp / 'repo'), len(tables))   # as the PC tool does
        for i, b in enumerate(tables.values()):
            f = next((self.tmp / f'repo/dm/games/{i}').rglob('shader_map.tsv')); self.assertEqual(f.read_bytes(), b); self.assertEqual(len(list(f.parent.iterdir())), 1 if i == 3 else 2)

    def test_both_builds_pack_and_both_sides_read(self):
        s2 = REPO / 's2/android/app/src/main' / JAVA / 'PackedTable.java'
        self.assertEqual(s2.read_text(encoding='utf-8'), SRC.read_text(encoding='utf-8'), 'the Switch 2 side has the same reader')
        for side in ('', 's2/'):
            g = (REPO / side / 'android/app/build.gradle').read_text(encoding='utf-8')
            self.assertIn("tools/pc-prep/packed_table.py", g); self.assertIn("'zip', zips.get().file('tools.zip')", g)
            e = (REPO / side / 'android/app/src/ondevice' / JAVA / 'PackEngine.java').read_text(encoding='utf-8')
            self.assertIn('f.getName().equals("shader_map.tsv") ? PackedTable.open(z, e.getName()) : z', e)


if __name__ == '__main__':
    unittest.main()
