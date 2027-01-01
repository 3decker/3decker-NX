"""Improve graphics (PicturePreset, PicturePresetUi): the one-tap picks of a game and their Off, which puts back exactly what the game had (on the JVM; skipped without a
JDK); the keys are the settings' own, nothing is on by default, and Reset to defaults clears it too."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS
import setting_keys

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_picks_and_off(self):
        with tempfile.TemporaryDirectory(prefix='preset_') as t:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(NX / 'PicturePreset.java'),
                             str(SRC / 'jvmtest/java/dev/nxnative/android/PicturePresetJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.PicturePresetJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wired(unittest.TestCase):
    def test_the_settings_own_keys(self):
        p, scale, fx = read(NX / 'PicturePreset.java'), read(NX / 'ResScale.java'), read(NX / 'PictureFx.java')
        keys = dict(re.findall(r'\b(SCALE|FX|DISTANT) = "(\w+)"', p))
        self.assertEqual(keys, {'SCALE': re.search(r'String KEY = "(\w+)"', scale).group(1), 'FX': re.search(r'String KEY = "(\w+)"', fx).group(1),
                                'DISTANT': re.search(r'String TEX = "(\w+)"', fx).group(1)})
        rows = setting_keys.rows()
        for k, typ in ((keys['SCALE'], 'i'), (keys['FX'], 's'), (keys['DISTANT'], 'i')):   # as PicturePresetUi.write stores them
            self.assertEqual(rows[k][0], typ, k)

    def test_reset_clears_it_and_no_code_carries_it(self):
        self.assertEqual(setting_keys.rows()['picture_preset'], ('s', 'GAME_ONLY', {'S1', 'RESET'}))

    def test_at_the_top_of_graphics(self):
        page = read(SRC / 'main/java/dev/peanuts/ui/GamePage.java')
        g = page[page.index('case GameAreas.GRAPHICS:\n' if 'case GameAreas.GRAPHICS:\n' in page else 'case GameAreas.GRAPHICS:'):]
        self.assertLess(g.index('PicturePresetUi.card('), g.index('got.recommend'))

    def test_heat_and_speed_are_said(self):
        ui = read(NX / 'PicturePresetUi.java')
        self.assertIn('the game can lose speed, the phone can get hot', ui)
        self.assertIn('close it and open it again', ui)


if __name__ == '__main__':
    unittest.main()
