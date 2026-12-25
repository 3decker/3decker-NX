"""3DECKER-NX: long copies do not fill memory with pages that wait for the storage: the importer's writer (dm/peanuts/import/nx_behind.h, tests/behind_test.c, from Peanuts Native
86749e35c), the app's copies (SteadyFile.java) and pack_android.py's copy of the shader library (copy_counted), in both trees; and every long copy uses them."""
import errno
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import javarun

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
APP = 'android/app/src/main/java/dev/nxnative/android'
sys.path.insert(0, str(REPO / 'scripts'))
import pack_android  # noqa: E402


class SteadyCopies(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_importer(self):
        d = REPO / 'dm/peanuts/import'
        with tempfile.TemporaryDirectory() as t:
            exe = Path(t) / 'behind.exe'
            subprocess.run([CC, '-std=gnu11', '-w', '-I', str(d), '-o', str(exe), str(d / 'tests/behind_test.c')], check=True)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_app(self):
        with tempfile.TemporaryDirectory() as t:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', t, str(REPO / APP / 'SteadyFile.java'), str(REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SteadyFileJvmTest.java')],
                        check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.SteadyFileJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_library_copy(self):
        name = 'fdatasync' if hasattr(os, 'fdatasync') else 'fsync'
        for err, stops in ((None, False), (errno.EINVAL, False), (errno.EIO, True)):
            with self.subTest(err), tempfile.TemporaryDirectory() as t:
                src, dst, seen = Path(t) / 'a', Path(t) / 'b', []
                with open(src, 'wb') as f: f.truncate(150 << 20); f.seek(100 << 20); f.write(b'here')
                def sync(fd):
                    seen.append(os.fstat(fd).st_size)
                    if err: raise OSError(err, 'x')
                with patch.object(pack_android.os, name, sync):
                    if stops:
                        with self.assertRaises(OSError): pack_android.copy_counted(src, dst, 'copying')
                        continue
                    pack_android.copy_counted(src, dst, 'copying')
                self.assertEqual(seen, [64 << 20, 128 << 20])
                self.assertEqual(dst.stat().st_size, 150 << 20)
                with open(dst, 'rb') as f: f.seek(100 << 20); self.assertEqual(f.read(4), b'here')

    def test_callers(self):
        one = [(REPO / t / APP / 'SteadyFile.java').read_bytes() for t in ('', 's2')]
        self.assertEqual(*one)
        for t in ('', 's2'):
            g, z = ((REPO / t / APP / f).read_text(encoding='utf-8') for f in ('GameCopy.java', 'PackZip.java'))
            self.assertIn('new SteadyFile(out)', g)
            self.assertEqual(z.count('new SteadyFile('), 2)
            self.assertNotIn('new FileOutputStream(', g + z)
            self.assertIn('behind >= 64 << 20', (REPO / t / 'scripts/pack_android.py').read_text(encoding='utf-8'))
        for f in ('nximport.c', 'nx_ncz.c', 'nx_direct.c'):
            self.assertIn('nx_behind(&behind, ', (REPO / 'dm/peanuts/import' / f).read_text(encoding='utf-8'), f)
        self.assertIn('sync_data()', (REPO / 's2/android/host/nxformat-android.patch').read_text(encoding='utf-8'))   # the Switch 2 converter has its own


if __name__ == '__main__':
    unittest.main()
