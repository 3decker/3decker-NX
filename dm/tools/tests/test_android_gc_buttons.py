"""The touch buttons of GameCube and Wii games on a device with two screen sizes (GcButtons.java with android/app/src/jvmtest's GcButtonsJvmTest): the fault with a foldable's two
sizes, the cure on both, and a set the player moved buttons in kept for its screen. And that the phone's side runs before Dolphin reads the places (GcButtonPlaces.java)."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
JAVA = SRC / 'main/java/dev/nxnative/android'


class Wiring(unittest.TestCase):
    def test_before_the_screen_is_made(self):
        menus = (JAVA / 'EmuMenus.java').read_text(encoding='utf-8')
        pre = menus[menus.index('void onActivityPreCreated('):]
        self.assertIn('GcButtonPlaces.beforeGame(a);', pre[:pre.index('@Override', 10)])   # InputOverlay reads and first writes the places as it is made

    def test_the_kept_sets_first(self):
        """The other screen's set is on the disk before Dolphin's file changes, and the mark goes with the places in one write"""
        s = (JAVA / 'GcButtonPlaces.java').read_text(encoding='utf-8')
        self.assertLess(s.index('if (!keep.commit()) return;'), s.index('.putString(MARK, here.toString()).commit()'))

    def test_the_replay_is_the_test_apps(self):
        """Back to the state before the update: only in the test app, and nothing it takes away is lost"""
        s = (JAVA / 'GcButtonPlaces.java').read_text(encoding='utf-8')
        self.assertEqual(s.count('replay(a, p, k)'), 1)
        self.assertIn('if (BuildConfig.NX_TEST) replay(a, p, k);', s)
        body = s[s.index('private static void replay('):]
        self.assertLess(body.index('if (!keep.commit()) return;'), body.index('p.edit().remove(MARK)'))
        self.assertEqual([f.name for f in JAVA.glob('*.java') if 'GcButtonsReplay.' in f.read_text(encoding='utf-8')], ['GcButtonPlaces.java'])


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_places(self):
        with tempfile.TemporaryDirectory() as t:
            files = [JAVA / 'GcButtons.java', JAVA / 'GcButtonsReplay.java', JAVA / 'GameOrientation.java', SRC / 'jvmtest/java/dev/nxnative/android/GcButtonsJvmTest.java']
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.GcButtonsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
