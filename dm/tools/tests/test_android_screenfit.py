"""The game window on large screens and under rounded corners (GameOrientation.java, OverlayInset.java with android/app/src/jvmtest's GameOrientationJvmTest): no fixed
orientation on a large screen, where the system letterboxes a landscape-locked window; the overlay's blocks inset by the window's rounded corners (issue #105).
The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


class Wiring(unittest.TestCase):
    def test_activity_uses_orientation_rule(self):
        t = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('GameOrientation.fixedLandscape(', t)
        self.assertGreaterEqual(t.count('fitOrientation();'), 2)   # onCreate and onConfigurationChanged (a fold)
        self.assertIn('android:screenOrientation="sensorLandscape"', (REPO / 'android/app/src/main/AndroidManifest.xml').read_text(encoding='utf-8'))   # phones keep it

    def test_screen_shape_and_rotation_wiring(self):
        a = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('ScreenShape.CHOICE.equals(aspect)', a)   # Aspect ratio > Screen shape passes the window's shape
        self.assertIn('ScreenShape.ratio(', a)
        self.assertIn('Prefs.rotationAuto(this)', a)   # Settings > Screen rotation: Automatic drops the orientation request
        self.assertIn('SCREEN_ORIENTATION_REVERSE_LANDSCAPE', a)   # the two fixed sides (#899)
        self.assertIn('SCREEN_ORIENTATION_LANDSCAPE', a)
        self.assertIn('{"Landscape", "Landscape (fixed)", "Reverse landscape (fixed)", "Automatic"}', (JAVA / 'Prefs.java').read_text(encoding='utf-8'))   # the stored choice is its place here
        gs = (JAVA / 'GameSettings.java').read_text(encoding='utf-8')
        self.assertIn('ScreenShape.CHOICE', gs)
        self.assertIn('Screen shape', gs)
        self.assertIn('"Screen rotation"', (JAVA / 'MainActivity.java').read_text(encoding='utf-8'))
        self.assertIn('defY()', (JAVA / 'TouchControls.java').read_text(encoding='utf-8'))   # a portrait window puts the picture at the top

    def test_other_consoles_rotation(self):
        """GameCube and Wii take the app's rotation for this run only, unless the player picked one in Dolphin; the retro screens take it at the start and after a fold"""
        s = (JAVA / 'GcRotation.java').read_text(encoding='utf-8')
        self.assertIn('PLAYERS = 1, THIS_RUN = 4;', s)
        self.assertLess(s.index('"areDolphinDirectoriesReady"'), s.index('config("exists"'))   # its native settings are not there before
        self.assertLess(s.index('config("exists"'), s.index('config("setInt"'))
        self.assertIn('config("deleteKey"', s[s.index('private void pause()'):s.index('private void apply()')])   # so Dolphin's page keeps the player's choice
        self.assertIn('GcRotation.install(app)', (JAVA / 'EmuScreens.java').read_text(encoding='utf-8'))
        self.assertIn('ROTATION_LANDSCAPE = 0, ROTATION_FIXED = 1, ROTATION_REVERSE = 2, ROTATION_AUTO = 3', (JAVA / 'Prefs.java').read_text(encoding='utf-8'))   # GameOrientation reads these places
        for p, name in (('gba', 'GbaActivity'), ('n64', 'N64Activity')):
            t = (REPO / f'android/app/src/{p}/java/dev/nxnative/android/{name}.java').read_text(encoding='utf-8')
            self.assertEqual(t.count('RetroScreen.turn(this);'), 2)

    def test_overlay_uses_insets(self):
        t = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('RoundedCorner.POSITION_TOP_RIGHT', t)
        self.assertIn('setOnApplyWindowInsetsListener', t)   # recomputed whenever the insets change
        self.assertIn('fpsBlock.inset(', t)   # the blocks the host draws too, not only the views
        self.assertIn('void inset(', (JAVA / 'Overlay.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ScreenFitJvm(unittest.TestCase):
    def run_jvm(self, src, test, name):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / src), str(TESTS / test)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.' + name], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_orientation(self): self.run_jvm('GameOrientation.java', 'GameOrientationJvmTest.java', 'GameOrientationJvmTest')
    def test_screen_shape(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / 'ScreenShape.java'), str(JAVA / 'GameOrientation.java'),
                                str(TESTS / 'ScreenShapeJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.ScreenShapeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_overlay_inset(self): self.run_jvm('OverlayInset.java', 'OverlayInsetJvmTest.java', 'OverlayInsetJvmTest')


if __name__ == '__main__':
    unittest.main()
