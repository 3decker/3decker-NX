"""3DECKER-NX: DriverGuard asks a game's player to switch to the System driver only after the second crash in a row with the same custom driver (DriverFails.java with
android/app/src/jvmtest's DriverFailsJvmTest), and after "Keep this driver" not again for that game and driver. A start that reaches its first frame or ends on its own
counts from zero again. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/DriverFailsJvmTest.java'


class Wiring(unittest.TestCase):
    def test_guard(self):
        g = (SRC / 'DriverGuard.java').read_text(encoding='utf-8')
        check = g[g.index('static boolean check(MainActivity a)'):]
        self.assertLess(check.index('if (!crashed(a, pid, m))'), check.index('DriverFails.bump('), 'only a crash counts')
        self.assertLess(check.index('DriverFails.offer('), check.index('new dev.peanuts.ui.Sheet(a)'), 'counted before the offer')
        self.assertIn('Prefs.gameKey(DriverFails.KEPT, title), driver)', check, 'Keep this driver is remembered')
        end = g[g.index('static void end(Context c)'):g.index('private static int pidOf(')]
        self.assertIn('remove(Prefs.gameKey(DriverFails.FAILS, title))', end, 'a start that worked resets the count')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DriverFailsJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC / 'DriverFails.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.DriverFailsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
