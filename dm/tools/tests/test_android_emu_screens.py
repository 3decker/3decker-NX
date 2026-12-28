"""The device's second screen for the emulators that come as libraries (EmuScreens.java): the 3DS main screen's layout (N3dsLayout, tested on the JVM), and the ways it must
not touch: a TV, a phone with one screen, the emulators' other processes. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

APP = Path(__file__).resolve().parents[3] / 'android/app'
JAVA = APP / 'src/main/java/dev/nxnative/android'
TESTS = APP / 'src/jvmtest/java/dev/nxnative/android'


class Wiring(unittest.TestCase):
    def setUp(self):
        self.text = (JAVA / 'EmuScreens.java').read_text(encoding='utf-8')

    def test_only_the_devices_own_second_screen(self):
        second = self.text[self.text.index('static Display second('):]
        second = second[:second.index('\n    }')]
        self.assertIn('own.getDisplayId() != Display.DEFAULT_DISPLAY || Screens.tvConnected(a)) return null;', second)
        self.assertIn('return Screens.second(a);', second)

    def test_the_apps_own_settings_file_is_not_written_from_the_emulators_process(self):
        self.assertIn('getSharedPreferences("tdx_3ds_screens", 0)', self.text)
        self.assertNotIn('Prefs.of(', self.text)

    def test_3ds_asks_again_while_android_refuses(self):
        t = self.text[self.text.index('class N3dsTouch'):]
        self.assertIn('"onDisplayChanged"', t)   # takes the display off Azahar's list of refused ones, then opens its window
        self.assertIn('if (!opens) return;', t)   # one screen: nothing is asked
        for line in ('quiet + "; " + main', 'window is on display', "refused the touch screen's window", '3DS second screen: '):
            self.assertIn(line, t)   # one line in the log each way

    def test_the_gamepads_window(self):
        t = (JAVA / 'WiiUPad.java').read_text(encoding='utf-8')
        self.assertIn('EmuScreens.window(getWindow());', t)
        self.assertIn('EmuScreens.window(getWindow());', (JAVA / 'NdsSecond.java').read_text(encoding='utf-8'))
        self.assertIn('Object n = Class.forName(INPUT).getMethod("getControllersCount")', t)   # without a GamePad the game takes no touch: the player is told
        self.assertIn('finger.cancel(); finger = null;', t)   # a window that goes leaves no finger down
        self.assertIn('FLAG_NOT_FOCUSABLE', self.text)   # the controller stays with the game
        self.assertIn('return tv != null ? tv : EmuScreens.second(a);', t)
        self.assertIn('getBoolean("wiiu_pad_screen", false)', (JAVA.parents[1] / 'peanuts/PeanutsPrefs.java').read_text(encoding='utf-8'))   # off until players say it works
        self.assertIn('getMethod("getPadImageArea")', t.replace('engine(', 'getMethod('))
        self.assertIn('p.setOnDismissListener(', t)   # an unplugged screen leaves no finger down either
        self.assertIn('return PeanutsPrefs.tvPlay(a) ? tv(', (JAVA.parents[1] / 'peanuts/Screens.java').read_text(encoding='utf-8'))   # a TV only with Play on the TV
        rules = (APP / 'proguard-rules.pro').read_text(encoding='utf-8')
        self.assertIn('-keep class androidx.lifecycle.ViewModelStore { *; }', rules)   # looked up by name


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Rules(unittest.TestCase):
    def jvm(self, name, *with_):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / f'{name}.java'), *(str(JAVA / f'{w}.java') for w in with_), str(TESTS / f'{name}JvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, f'dev.nxnative.android.{name}JvmTest'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_3ds_layout(self):
        self.jvm('N3dsLayout')

    def test_3ds_second_screen(self):
        self.jvm('N3dsSecond', 'N3dsLayout')

    def test_ds_pictures(self):
        self.jvm('NdsTwo')

    def test_gamepad_touch(self):
        self.jvm('PadTouch')

    def test_gamepad_picture(self):
        self.jvm('PadArea')


if __name__ == '__main__':
    unittest.main()
