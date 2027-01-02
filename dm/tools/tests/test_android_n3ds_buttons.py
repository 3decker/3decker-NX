"""3DECKER-NX: the 3DS touch buttons on any shape of screen (android/3dslib/azahar-2127.1.1-buttons.patch, its OverlayPlaces.java): the class is taken out of the patch and
android/app/src/jvmtest's OverlayPlacesJvmTest tries it on folds, tablets, phones and square screens (skipped without a JDK); and the patch uses it at every size change."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
PATCH = REPO / 'android/3dslib/azahar-2127.1.1-buttons.patch'
TEST = REPO / 'android/app/src/jvmtest/java/org/citra/citra_emu/overlay/OverlayPlacesJvmTest.java'


def added(name):
    """The lines the patch adds to this file"""
    part = [p for p in PATCH.read_text(encoding='utf-8').split('\ndiff --git ') if p.splitlines()[0].endswith('/' + name)]
    assert len(part) == 1, name
    return '\n'.join(l[1:] for l in part[0].splitlines() if l.startswith('+') and not l.startswith('+++ ')) + '\n'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_places_on_every_screen(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / 'OverlayPlaces.java'
            src.write_text(added('OverlayPlaces.java'), encoding='utf-8')
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(src), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'org.citra.citra_emu.overlay.OverlayPlacesJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


class Wiring(unittest.TestCase):
    def test_used_at_every_change(self):
        kt = added('InputOverlay.kt')
        self.assertIn('        placeControls()\n', kt)
        size = kt[kt.index('override fun onSizeChanged('):]
        self.assertLess(size.index('releaseControls()'), size.index('refreshControls()'))   # no button stays pressed over a fold
        self.assertIn('OverlayPlaces.moved(preferences.all, sharedPrefsId, x, y, width, height)', kt)
        self.assertIn('OverlayPlaces.chosen(preferences.all, width, height)', kt)
        self.assertIn('OverlayPlaces.unit(', kt)   # the size of the buttons and of the places come from one side
        self.assertEqual(kt.count(' to intArrayOf('), 34)   # 17 buttons, both ways of holding the phone

    def test_the_readme_says_it(self):
        self.assertIn(PATCH.name, (PATCH.parent / 'README.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
