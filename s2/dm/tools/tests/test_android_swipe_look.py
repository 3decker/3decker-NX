"""Swipe to look: SwipeLook on the JVM (SwipeLookJvmTest) and that TouchControls gives it only a touch on no control, off by default, for each game."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SwipeLookJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SwipeLookJvm(unittest.TestCase):
    def test_rule(self):
        tmp = Path(tempfile.mkdtemp(prefix='swipelook_'))
        try:
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(tmp), str(SRC / 'SwipeLook.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', str(tmp), 'dev.nxnative.android.SwipeLookJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SwipeLookWiring(unittest.TestCase):
    def test_off_by_default_and_per_game(self):
        tc = (SRC / 'TouchControls.java').read_text(encoding='utf-8')
        self.assertIn('getBoolean(Prefs.gameKey("swipe_look", titleId), false)', tc)
        self.assertIn('if (!look || !input || lookId >= 0 || !active()) return false;', tc)
        self.assertIn('controls.setSwipeLook(TouchControls.swipeLook(this, id));', (SRC / 'GameActivity.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
