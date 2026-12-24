"""3DECKER-NX: how a Switch 2 game's process ends (ExitSteps.java with android/app/src/jvmtest's ExitStepsJvmTest): the game's save, then one end, each with a limit; and that
every stop goes through it. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ExitStepsJvmTest.java'


class Wiring(unittest.TestCase):
    def test_every_stop_asks_the_game(self):
        g = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('ExitRequest.then(this, this::endNow);', g[g.index('    void end() {'):g.index('    private void endNow() {')])
        self.assertIn('ExitRequest.then(this, this::endProcess);', g[g.index('protected void onDestroy() {'):])
        self.assertIn('ExitRequest.then(act,', (JAVA / 'SidePanel.java').read_text(encoding='utf-8'))
        # the end's own steps (0.3 s, the cover's 2 s, the save's 3 s) fit before ExitSteps ends the process itself
        self.assertIn('END_COVER_MS = 2000;', g)
        self.assertIn('END_SAVE_MS = 3000;', g)
        self.assertIn('END_MS = 8000;', (JAVA / 'ExitRequest.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_steps(self):
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'ExitSteps.java'), str(TEST)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(['java', '-cp', t, 'dev.nxnative.android.ExitStepsJvmTest'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
