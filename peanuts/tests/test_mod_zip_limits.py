"""3DECKER-NX: a mod's zip that unpacks to too much. ModImporter.extractZip counts what it writes (files and bytes, whatever the zip states), stops at its
limits or when the storage is nearly full, and leaves nothing behind; ModFetch.slice has the same limits. Plain javac/java, small limits."""
import io
import shutil
import struct
import sys as _sys
import tempfile
import unittest
import zipfile
from pathlib import Path
_sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
MODS = REPO / 'android/app/src/main/java/dev/peanuts/mods'
SRCS = [MODS / n for n in ('ModStore.java', 'ModImporter.java', 'ModPort.java', 'PortInstall.java', 'Sarc.java', 'Msbt.java', 'Bntx.java', 'Bflan.java', 'Bflyt.java')] + [MODS.parent.parent / 'nxnative/android/CopyTree.java']

RUNNER = r'''
package dev.peanuts.mods;
import java.io.*;
public final class ZipLimitsRun {
    public static void main(String[] a) throws Exception {
        File st = new File(a[1]);
        st.mkdirs();
        long free = Long.parseLong(a[4]);
        ModImporter.Budget b = new ModImporter.Budget(st, Integer.parseInt(a[2]), Long.parseLong(a[3])) { @Override long free() { return free; } };
        try (InputStream in = new FileInputStream(a[0])) { ModImporter.extractZip(in, st, 0, null, b); System.out.println("OK"); }
        catch (IOException e) { System.out.println("REFUSED " + e.getMessage()); }
        System.out.println(ModImporter.MAX_FILES + " " + ModImporter.MAX_BYTES + " " + new ModImporter.Budget(new File(st, "not/yet/there")).free());
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ZipLimits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.classes = cls.tmp / 'classes'
        cls.classes.mkdir()
        runner = cls.tmp / 'ZipLimitsRun.java'
        runner.write_text(RUNNER, encoding='utf-8', newline='')
        c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.classes), *map(str, SRCS), str(runner)], capture_output=True, text=True)
        assert c.returncode == 0, c.stdout + c.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def unpack(self, data, files=100, size=1 << 20, free=1 << 40):
        d = Path(tempfile.mkdtemp(dir=self.tmp))
        (d / 'm.zip').write_bytes(data)
        r = javarun.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.ZipLimitsRun', str(d / 'm.zip'), str(d / 'st'), str(files), str(size), str(free)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout.strip().splitlines()
        return out[0], d / 'st', out[1].split()

    @staticmethod
    def zip_of(files):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, data in files.items():
                z.writestr(n, data)
        return b.getvalue()

    def test_a_small_zip_that_unpacks_to_too_much(self):
        data = self.zip_of({'M/romfs/a.bin': b'x', 'M/romfs/b.bin': bytes(3 << 20)})
        self.assertLess(len(data), 10000)
        out, st, _ = self.unpack(data)
        self.assertTrue(out.startswith('REFUSED It unpacks to more than '), out)
        self.assertFalse(st.exists(), 'what had been unpacked stays')

    def test_the_bytes_written_count_and_not_the_size_the_zip_states(self):
        data = bytearray(self.zip_of({'M/romfs/b.bin': bytes(3 << 20)}))
        struct.pack_into('<I', data, 22, 10)   # the local header's size, and the directory's
        struct.pack_into('<I', data, data.index(b'PK\x01\x02') + 24, 10)
        out, st, _ = self.unpack(bytes(data))
        self.assertTrue(out.startswith('REFUSED It unpacks to more than '), out)
        self.assertFalse(st.exists())

    def test_too_many_files_or_folders(self):
        for name in ('M/romfs/%d', 'M/romfs/%d/'):
            out, st, _ = self.unpack(self.zip_of({name % i: b'' for i in range(101)}))
            self.assertTrue(out.startswith('REFUSED It holds more than 100 files'), out)
            self.assertFalse(st.exists())

    def test_the_storage_is_not_filled(self):
        out, st, _ = self.unpack(self.zip_of({'M/romfs/a.bin': b'x' * 1000}), free=100 << 20)
        self.assertTrue(out.startswith('REFUSED There is not enough free space'), out)
        self.assertFalse(st.exists())

    def test_at_the_limits_it_installs(self):
        out, st, _ = self.unpack(self.zip_of({'M/romfs/%d' % i: b'1234' for i in range(100)}), size=400)
        self.assertEqual(out, 'OK')
        self.assertEqual(len(list((st / 'M/romfs').iterdir())), 100)

    def test_the_largest_mods_seen_fit(self):
        _, _, (files, size, free) = self.unpack(self.zip_of({'romfs/a': b'1'}))
        self.assertGreaterEqual(int(files), 3 * 64999)        # a Pokemon Scarlet mod's first part: 0.96 GiB, 3.56 GiB unpacked, 64,999 files
        self.assertGreaterEqual(int(size), 8 << 30)           # that ratio at the 2 GB the app downloads
        self.assertGreater(int(free), 0)                      # of a folder not made yet

    def test_the_folder_taken_out_of_a_download_has_the_limits_too(self):
        s = (MODS / 'ModFetch.java').read_text(encoding='utf-8')
        s = s[s.index('static void slice('):s.index('private static ZipFile open(')]
        self.assertIn('new ModImporter.Budget(out)', s)
        self.assertLess(s.index('budget.bytes(r)'), s.index('o.write(b, 0, r)'))


if __name__ == '__main__':
    unittest.main()
