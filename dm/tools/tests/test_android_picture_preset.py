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
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'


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
        self.assertEqual(setting_keys.rows()['picture_preset'], ('s', 'GAME_ONLY', {'S1', 'S2', 'RESET'}))

    def test_at_the_top_of_graphics(self):
        page = read(SRC / 'main/java/dev/peanuts/ui/GamePage.java')
        g = page[page.index('case GameAreas.GRAPHICS:\n' if 'case GameAreas.GRAPHICS:\n' in page else 'case GameAreas.GRAPHICS:'):]
        self.assertLess(g.index('PicturePresetUi.card('), g.index('got.recommend'))

    def test_heat_and_speed_are_said(self):
        ui = read(NX / 'PicturePresetUi.java')
        self.assertIn('the game can lose speed, the phone can get hot', ui)
        self.assertIn('close it and open it again', ui)

    def test_nothing_promised_that_a_game_may_not_give(self):
        ui = read(NX / 'PicturePresetUi.java')
        self.assertIn('It adds no detail', ui)
        for t in ('Sharper picture', 'more speed and less heat'):
            self.assertNotIn(t, ui)
        for size in re.findall(r'"(Drawn [^"]*)"', ui):
            self.assertIn('where the game allows it', size)
        self.assertIn('!n.scales ? PRETTY_SIZE', ui)   # a game whose size stays: the text does not say larger

    def test_in_the_panel(self):
        ui, panel = read(NX / 'PicturePresetUi.java'), read(NX / 'SidePanel.java')
        self.assertIn('PicturePresetUi.panel(act, game(), box, ID_PRESET', panel)
        self.assertIn('if (ResScale.quarters(a, id) != before) ResScale.push(a, id);', ui)   # the size at once too
        self.assertIn('.live() ? LIVE : "Applies at the next start."', ui)


class Switch2(unittest.TestCase):
    def test_the_same_picks(self):
        self.assertEqual(read(S2 / 'PicturePreset.java'), read(NX / 'PicturePreset.java'))
        s2, ui = read(S2 / 'PicturePresetUi.java'), read(NX / 'PicturePresetUi.java')
        texts = re.findall(r'"([A-Z][^"]+)"', s2)
        self.assertGreater(len(texts), 8)
        for t in texts:   # so the app's tables carry them
            self.assertIn('"%s"' % t, ui)

    def test_only_what_its_engine_has(self):
        s2 = read(S2 / 'PicturePresetUi.java')
        self.assertIn('NAMES = {"Off", "Crisp", "Pretty"}', s2)   # no scale for every game: no Fast, nothing drawn larger
        self.assertNotIn('"Drawn ', s2)
        self.assertIn('PictureFx.tex(c, id), false, true)', s2)
        fx = read(S2 / 'PictureFx.java')
        for k in ('picture_fx', 'distant_tex'):
            self.assertIn('"%s"' % k, fx)
        self.assertIn('PicturePresetUi.card(', read(S2 / 'GameSettings.java'))
        self.assertIn('PicturePresetUi.choices(', read(S2 / 'SidePanel.java'))


if __name__ == '__main__':
    unittest.main()
