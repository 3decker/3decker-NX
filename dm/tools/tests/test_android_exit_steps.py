"""How a game's process ends (ExitSteps.java with android/app/src/jvmtest's ExitStepsJvmTest): the game's save, the shader cache's save, one end, each with a limit; and
that only the game's own screen ends the game (a removed task of the companion's screen does not). The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ExitStepsJvmTest.java'


class Wiring(unittest.TestCase):
    def test_no_other_task_ends_the_game(self):
        self.assertNotIn('onTaskRemoved', (JAVA / 'peanuts/GameHold.java').read_text(encoding='utf-8'))
        self.assertIn('if (isFinishing() && !ExitRequest.asked()', (JAVA / 'nxnative/android/GameActivity.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_steps(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'nxnative/android/ExitSteps.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.ExitStepsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
