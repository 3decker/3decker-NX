"""When Home's looks at the game's process mean that a game ended (GameEnd.java with android/app/src/jvmtest's GameEndJvmTest): a game that is still being started is
not over, so Home does not come back over it on a device with two screens; one that began and is gone is, so Home takes the controller back from a TV (report 1151)."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android/GameEnd.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/GameEndJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_looks(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.GameEndJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
