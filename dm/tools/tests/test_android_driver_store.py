"""3DECKER-NX: the app's one GPU driver store (DriverStore.java, DriverZip.importFolder) on the JVM: javac compiles them with android/app/src/jvmtest's
DriverStoreJvmTest: content hashes, an import that finds an identical driver instead of copying it, a taken name that gets -2 (never a replacement), a folder
that is not a driver refused, Switch 2's old store moved in with its picks following a rename, an emulator's folder mirrored (hard links) and cleared, Dolphin's
GFX.ini and Cemu's settings.xml edited in place, and the rule that a console's pick is applied once. Skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/DriverStoreJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DriverStoreJvm(unittest.TestCase):
    def test_store(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(d / 'classes'), str(SRC / 'DriverStore.java'), str(SRC / 'DriverZip.java'),
                             str(SRC / 'Streams.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.DriverStoreJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)

    def test_android10_imports(self):   # DriverAbi: a driver whose library asks for functions Android's C library has from 11 on (report 1053)
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-d', d, str(SRC / 'DriverAbi.java'), str(TEST.with_name('DriverAbiJvmTest.java'))], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.DriverAbiJvmTest', d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
