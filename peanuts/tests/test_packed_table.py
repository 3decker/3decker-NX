"""3DECKER-NX: the shader maps and the pairs tables packed in the APK (tools/pc-prep/packed_table.py) are the same bytes again on the phone (PackedTable.java,
PackedPairs.java) and on the PC."""
import hashlib
import os
import random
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
import packed_table as pt  # noqa: E402

JAVA = 'java/dev/nxnative/android/'
SRC = REPO / 'android/app/src/main' / JAVA / 'PackedTable.java'
PAIRS = SRC.with_name('PackedPairs.java')
MAIN = '''package dev.nxnative.android;
import java.io.*;
import java.security.MessageDigest;
import java.util.zip.*;
/** Reads each table of a zip as PackNative.unzip does: name, SHA-256 of what came out, or the error */
public final class PackedTableMain {
    public static void main(String[] a) throws Exception {
        byte[] buf = new byte[1 << 16];
        long t0 = System.nanoTime(), all = 0;
        long[][] keys = new long[1][];
        try (ZipInputStream z = new ZipInputStream(new BufferedInputStream(new FileInputStream(a[0])))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                String n = e.getName();
                boolean map = n.endsWith("/shader_map.tsv");
                if (!map && !n.endsWith("_pairs.tsv")) continue;
                if (map && a.length > 1 && a[1].equals("keys")) {   // the map of the pairs tables after it
                    keys[0] = PackedPairs.keys(PackedTable.open(z, n));
                    continue;
                }
                MessageDigest d = MessageDigest.getInstance("SHA-256");
                String said;
                try {
                    InputStream in = map ? PackedTable.open(z, n) : PackedPairs.open(z, n, () -> keys[0]);
                    if (a[a.length - 1].equals("bytes")) { int b; while ((b = in.read()) >= 0) d.update((byte) b); }   // a byte at a time
                    else for (int k; (k = in.read(buf)) > 0; all += k) d.update(buf, 0, k);
                    if (in.read() != -1) throw new IOException("reads on after its end");
                    in.close();   // the zip stays open
                    StringBuilder s = new StringBuilder();
                    for (byte b : d.digest()) s.append(String.format("%02x", b));
                    said = s.toString();
                } catch (IOException x) { said = "error " + x.getMessage().replace('\\n', ' '); }
                System.out.println(n + "\\t" + said);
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
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.tmp), str(SRC), str(PAIRS), str(cls.tmp / 'PackedTableMain.java')], check=True)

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

    # ---- the pairs tables ----
    def pairs_java(self, jobs, *mode):
        """jobs: [(a map's bytes, its pairs tables' bytes)], each as they lie in the zip; what each pairs table read as"""
        z = self.tmp / 'pairs.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as o:
            for i, (m, tables) in enumerate(jobs):
                o.writestr(f'dm/games/{i}/shader_map.tsv', m)
                for k, b in enumerate(tables): o.writestr(f'dm/games/{i}/{k}_pairs.tsv', b)
        r = javarun.run(['java', '-Xmx48m', '-cp', str(self.tmp), 'dev.nxnative.android.PackedTableMain', str(z), 'keys', *mode], check=True, capture_output=True, text=True)
        return [l.split('\t')[1] for l in r.stdout.splitlines()]

    def same_pairs(self, jobs, *mode):
        """[(a map, {name: a pairs table})], plain: packed and unpacked by both readers, with the map packed or plain; a plain table goes through as it is"""
        forms, want, names = ([], [], []), [], []
        for m, tables in jobs:
            keys = pt.map_keys(m); packed = []
            for n, b in tables.items():
                p = pt.pack_pairs(b, keys); packed.append(p); want.append(hashlib.sha256(b).hexdigest()); names.append(n)
                self.assertTrue(pt.is_packed_pairs(p)); self.assertFalse(pt.is_packed(p)); self.assertEqual(pt.unpack_pairs(p, keys, n), b, n)
            forms[0].append((pt.pack(m), packed)); forms[1].append((m, packed)); forms[2].append((m, list(tables.values())))
        if not self.java: self.skipTest('no JDK')
        for form in forms:
            for n, got, w in zip(names, self.pairs_java(form, *mode), want, strict=True): self.assertEqual(got, w, n)

    def odd_pairs(self):
        rnd = random.Random(9)
        ks = sorted({rnd.getrandbits(64) for _ in range(70000)} | {0, 1, 2 ** 63, 2 ** 64 - 1})
        m = H + ''.join(row('a.bin', i, 'vertex', k, 'x') for i, k in enumerate(rnd.sample(ks, len(ks)))) + row('b.bin', 7, 'pixel', ks[3], 'twice') + 'a.bin\t1\tvertex\tABCDEF0123456789\tx\n'
        r = lambda a, b, end='\n': f'{a:016x}\t{b:016x}{end}'
        few = r(ks[0], ks[5]) + r(ks[0], ks[2]) + r(ks[-1], ks[-1]) + r(ks[0], ks[0])
        out = {
            'empty': '', 'one newline': '\n', 'heading': '# vertex\tpixel\n', 'usual': '# vertex\tpixel\n' + few, 'no final newline': few[:-1], 'CRLF': few.replace('\n', '\r\n'), 'comment at the end': few + '# end',
            'a key that is not in the map': few + r(ks[0], 5) + r(6, ks[0]) + few, 'capital keys': 'ABCDEF0123456789\t' + f'{ks[1]:016x}\n' + few, 'a third column': few + r(ks[0], ks[1], '\tx\n') + few,
            'a space': few + f'{ks[0]:016x} {ks[1]:016x}\n', 'the same row twice': few + few, 'first and last': ''.join(r(ks[i % 2 - 1], ks[i // 2 % 2 - 1]) for i in range(9)),
            'many rows': ''.join(r(a := rnd.choice(ks), rnd.choice(ks)) + r(a, rnd.choice(ks)) for _ in range(pt.ROWS + 3)), 'a long comment': few + '#' * (pt.TEXT + 9) + '\n' + few,
        }
        out = {k: v.encode() for k, v in out.items()}
        out['not UTF-8'] = few.encode() + b'\xff\xfe\x00\n\x00\x93'
        return m.encode(), out

    def test_odd_pairs(self):
        m, tables = self.odd_pairs()
        self.same_pairs([(m, tables), (b'', {'no map keys': tables['usual'], 'no map keys, empty': b''}), (m[:-1], {'a map without its last newline': tables['usual']})])
        self.same_pairs([(m, {k: v for k, v in tables.items() if len(v) < 100000})], 'bytes')

    def test_keys_are_the_same_on_both_sides(self):
        """What both read as a map's keys, for maps of every shape: a table packed with them reads back"""
        few = f'{1:016x}\t{5:016x}\n'.encode()
        self.same_pairs([(m, {n: few}) for n, m in odd().items()])

    def test_shipped_pairs(self):
        """Every profile's pairs tables, with its own map: all of them, except the largest maps without NX_ALL_TABLES=1"""
        maps = sorted([*(REPO / 'dm/games').rglob('shader_map.tsv'), *(REPO / 's2/dm/games').rglob('shader_map.tsv')])
        jobs = [(f, [p for p in (f.with_name(t) for t in pt.PAIRS) if p.is_file()]) for f in maps if os.environ.get('NX_ALL_TABLES') or f.stat().st_size < 12_000_000]
        jobs = [j for j in jobs if j[1]]; self.assertGreater(len(jobs), 400)
        for at in range(0, len(jobs), 60): self.same_pairs([(m.read_bytes(), {str(p.relative_to(REPO)): p.read_bytes() for p in ps}) for m, ps in jobs[at:at + 60]])

    def test_damaged_pairs_are_an_error_that_names_the_table(self):
        m, tables = self.odd_pairs(); m = m.split(b'\n'); m = b'\n'.join(m[:40]) + b'\n'   # a small map, so that a changed byte is often a key that is not there
        keys = pt.map_keys(m); rows = b''.join(b'%b\t%b\n' % (keys[i % 7], keys[i * 3 % 30]) for i in range(40))
        good = pt.pack_pairs(b'# x\n' + rows + b'# y\n', keys)
        bad = {'cut': good[:-1], 'cut early': good[:30], 'longer': good + b'x', 'another version': good[:4] + b'\x02' + good[5:]}
        for i in range(5, len(good)):
            for bit in (1, 128): bad[f'byte {i} {bit}'] = good[:i] + bytes([good[i] ^ bit]) + good[i + 1:]
        for n, b in bad.items():
            with self.assertRaises(pt.Damaged, msg=n) as e: pt.unpack_pairs(b, keys, 'dm/games/X/shader_pairs.tsv')
            self.assertIn('dm/games/X/shader_pairs.tsv', str(e.exception))
        other = b'\n'.join(l for l in m.split(b'\n') if keys[3] not in l); swapped = m.replace(keys[3], b'0' * 15 + b'3')
        for o in (other, swapped):
            with self.assertRaises(pt.Damaged): pt.unpack_pairs(good, pt.map_keys(o))
        if not self.java: self.skipTest('no JDK')
        got = self.pairs_java([(m, list(bad.values())), (other, [good]), (swapped, [good])])
        self.assertEqual(len(got), len(bad) + 2)
        for n, g in zip([*bad, 'a map with a key less', 'another map'], got): self.assertRegex(g, r"^error The app's list for this game is damaged\. .*dm/games/\d/\d+_pairs\.tsv \(packed shader pairs\): ", n)

    def test_zip_with_pairs(self):
        m, tables = self.odd_pairs(); src, dst = self.tmp / 'c.zip', self.tmp / 'd.zip'
        files = {'dm/games/A/game.tsv': b'a', 'dm/games/A/pso_pairs.tsv': tables['usual'], 'dm/games/A/shader_facts.tsv': b'f', 'dm/games/A/shader_map.tsv': m, 'dm/games/A/shader_pairs.tsv': tables['many rows'],
                 'dm/games/B/shader_pairs.tsv': tables['usual'], 'dm/games/C/build_tables/ab/pso_pairs.tsv': b'', 'dm/games/C/build_tables/ab/shader_map.tsv': m, 'dm/tools/shader_pairs.tsv': tables['usual']}
        with zipfile.ZipFile(src, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, b in files.items(): z.writestr(n, b)
        pack = lambda a, b: javarun.subprocess.run([sys.executable, '-I', '-X', 'utf8', str(REPO / 'tools/pc-prep/packed_table.py'), 'zip', str(a), str(b)], capture_output=True, text=True)
        r = pack(src, dst); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn('2 shader maps packed', r.stdout); self.assertIn('3 pairs tables', r.stdout)
        with zipfile.ZipFile(dst) as z:
            names = z.namelist(); self.assertEqual(sorted(names), sorted(files))
            self.assertEqual(names[:5], ['dm/games/A/' + n + '.tsv' for n in ('game', 'shader_facts', 'shader_map', 'shader_pairs', 'pso_pairs')], 'the map before the tables read with it')
            self.assertEqual({n for n in names if pt.is_packed_pairs(z.read(n))}, {n for n in names if n.endswith('_pairs.tsv') and '/A/' in n or '/C/' in n and 'pairs' in n}, 'no map: as it is')
            z.extractall(self.tmp / 'repo2')
        self.assertEqual(pt.unpack_tree(self.tmp / 'repo2'), 5)
        for n, b in files.items(): self.assertEqual((self.tmp / 'repo2' / n).read_bytes(), b, n)
        r = pack(dst, self.tmp / 'e.zip'); self.assertNotEqual(r.returncode, 0); self.assertIn('packed already', r.stderr)

    def test_both_builds_pack_and_both_sides_read(self):
        s2 = REPO / 's2/android/app/src/main' / JAVA / 'PackedTable.java'
        self.assertEqual(s2.read_text(encoding='utf-8'), SRC.read_text(encoding='utf-8'), 'the Switch 2 side has the same reader')
        self.assertEqual((s2.with_name('PackedPairs.java')).read_text(encoding='utf-8'), PAIRS.read_text(encoding='utf-8'))
        for side in ('', 's2/'):
            g = (REPO / side / 'android/app/build.gradle').read_text(encoding='utf-8')
            self.assertIn("tools/pc-prep/packed_table.py", g); self.assertIn("'zip', zips.get().file('tools.zip')", g)
            e = (REPO / side / 'android/app/src/ondevice' / JAVA / 'ToolsUnpack.java').read_text(encoding='utf-8')
            self.assertIn('f.getName().equals("shader_map.tsv") ? PackedTable.open(z, n)', e); self.assertIn('PackedPairs.open(z, n, () -> mapKeys(f)) : z;', e)


if __name__ == '__main__':
    unittest.main()
