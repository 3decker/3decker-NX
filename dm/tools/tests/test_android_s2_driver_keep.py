"""3DECKER-NX: in the app's shared GPU driver store, the Switch 2 side's ThorProfile.dropRetired never deletes a retired bundled build that any console picks:
android/s2lib/import_s2.py adds 3decker-NX's own settings (Switch 1's picks, ConsoleDrivers' GameCube / Wii, Wii U and 3DS picks) to its keep set through the
generated S2DriverKeep, which S2DriverKeepJvmTest runs on the JVM. Also checks the rewrite of ThorProfile.java itself. Skipped without a JDK (the JVM part)."""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
IMPORT = REPO / 'android/s2lib/import_s2.py'
THOR = REPO / 's2/android/app/src/main/java/dev/nxnative/android/ThorProfile.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/s2/S2DriverKeepJvmTest.java'


def load():
    spec = importlib.util.spec_from_file_location('import_s2', IMPORT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class S2DriverKeep(unittest.TestCase):
    def test_rewrite(self):
        out = load().convert_java(THOR.read_text(encoding='utf-8'), {}, 'ThorProfile.java')
        self.assertIn('keep.addAll(S2DriverKeep.picks(Prefs.of(c).getAll(), dev.nxnative.android.Prefs.open(c, "launcher").getAll()', out)
        self.assertNotIn('getSharedPreferences("s2_" + "launcher"', out)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_keep(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / 'S2DriverKeep.java'
            src.write_text(load().S2DRIVERKEEP, encoding='utf-8')
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-d', str(d / 'classes'), str(src), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.s2.S2DriverKeepJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


if __name__ == '__main__':
    unittest.main()
