"""One controller for the two players of a game that wants two (DuoPad.java, the game option DM_PAD_DUO): DuoPadJvmTest on the JVM, and the activity sends every pad event through
it. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'


class Wiring(unittest.TestCase):
    def test_activity_uses_it(self):
        t = (APP / 'main/java/dev/nxnative/android/GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('padKey(e.getDeviceId(), e.getKeyCode(), e.getAction() == KeyEvent.ACTION_DOWN)', t)
        self.assertIn('padAxes(e.getDeviceId(), have, axisValues)', t)
        self.assertIn('"DM_PAD_DUO"', t)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DuoPadJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(APP / 'main/java/dev/nxnative/android/DuoPad.java'),
                                str(APP / 'jvmtest/java/dev/nxnative/android/DuoPadJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.DuoPadJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
