"""3DECKER-NX: FrameCap.java, the one frame rate cap model (one stored meaning per value, one list of rates), and Prefs.capModel's one-time move of the
launcher file to it (FrameRateCaps.modelEdits). FrameCapJvmTest runs every value model 1 could have stored through both readers (the frame limit list's
Prefs.paceCap, the fps_target list's Prefs.fpsCap), for a game's own value and the main screen's, before and after the move. Skipped without a JDK."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/FrameCapJvmTest.java'
STUB = 'package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_PROFILES = ""; }\n'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'BuildConfig.java').write_text(STUB, encoding='utf-8', newline='')
            srcs = [JAVA / n for n in ('FrameCap.java', 'FrameRateCaps.java', 'Profile.java')] + [t / 'BuildConfig.java', TEST]
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(t / 'c'), *map(str, srcs)], capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
            r = javarun.run(['java', '-ea', '-cp', str(t / 'c'), 'dev.nxnative.android.FrameCapJvmTest'], capture_output=True, text=True)
            cls.rc, cls.err = r.returncode, r.stderr
            cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines() if '\t' in l)

    def test_every_legacy_value_reads_as_before(self):
        self.assertEqual(self.rc, 0, self.err)
        self.assertGreater(int(self.out['cases']), 600)

    def test_lists_cut_from_one(self):
        """The lists the menus, the host and adb used before, unchanged, now cut from FrameCap.RATES"""
        self.assertEqual(self.out['targetBase'], '[0, 60, 30, 20, 15]')    # Prefs.FPS_CAPS (Recommend.CAPS index for index)
        self.assertEqual(self.out['paceBase'], '[0, 45, 40, 30, 20]')      # Prefs.PACE_CAPS (Recommend.PACE)
        self.assertEqual(self.out['targetMenu'], '[0, 120, 90, 60, 45, 40, 30, 20, 15]')
        self.assertEqual(self.out['limitMenu'], '[-2, 120, 90, 0, 45, 40, 30, 20]')
        self.assertEqual(self.out['globalMenu'], '[-1, 0, 60, 30, 20, 15]')   # adb's set fps_cap for every game
        self.assertEqual(self.out['rates'], '[-2, 120, 90, 0, 45, 40, 30, 20] [-2, 90, 0, 45, 40, 30, 20] [-2, 0, 45, 40, 30, 20] [-2, 30, 20] [-2, 0, 45, 40, 30, 20]')

    def test_words_and_switch2_copies(self):
        """The recommend rows' words come from the same lists; the Switch 2 side (vendored, built apart, no FrameCap) keeps literal copies that must match them"""
        self.assertEqual(self.out['capsWords'], '[own, 60, 30, 20, 15]')
        self.assertEqual(self.out['paceWords'], '[60, 45, 40, 30, 20]')
        s2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
        prefs, rec = (s2 / 'Prefs.java').read_text(encoding='utf-8'), (s2 / 'Recommend.java').read_text(encoding='utf-8')
        self.assertIn('static final int[] FPS_CAPS = {' + self.out['targetBase'][1:-1] + '};', prefs)
        self.assertIn('static final int[] PACE_CAPS = {' + self.out['paceBase'][1:-1] + '};', prefs)
        self.assertIn('static final String[] CAPS = {' + ', '.join('"%s"' % w for w in self.out['capsWords'][1:-1].split(', ')) + '};', rec)
        self.assertIn('static final String[] PACE = {' + ', '.join('"%s"' % w for w in self.out['paceWords'][1:-1].split(', ')) + '};', rec)

    def test_move_once(self):
        self.assertEqual(self.out['file'], '{fps_cap=-2, fps_cap@AAAAAAAAAAAAAAAA=60, fps_cap@BBBBBBBBBBBBBBBB=-2, fps_cap@EEEEEEEEEEEEEEEE=30, fps_cap_model=2, '
                                           'hold60@AAAAAAAAAAAAAAAA=true}')


class Sources(unittest.TestCase):
    def test_lists_and_writers(self):
        prefs = (JAVA / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('static final int[] FPS_CAPS = FrameCap.targetBase();', prefs)
        self.assertIn('static final int[] PACE_CAPS = FrameCap.paceBase();', prefs)
        self.assertIn('GLOBAL_CAPS = dev.nxnative.android.FrameCap.globalMenu();', (REPO / 'android/app/src/main/java/dev/peanuts/ctl/Settings.java').read_text(encoding='utf-8'))
        # every write of a cap goes through the model: the main screen's, a game's, and a shared code's
        self.assertIn('putInt("fps_cap", FrameCap.fromTarget(v))', prefs)
        self.assertIn('putInt(gameKey("fps_cap", titleId), storedCapOf(titleId, v))', prefs)
        self.assertEqual(prefs.count('putInt(gameKey("fps_cap"'), 1)
        self.assertIn('SettingsCode.stored(v.getKey(), v.getValue(), limitList)', (JAVA / 'CommunitySettings.java').read_text(encoding='utf-8'))
        self.assertIn('FrameRateCaps.savedIn(xml, key, Prefs.storedCapOf(id, v))', (JAVA / 'GameActivity.java').read_text(encoding='utf-8'))

    def test_a_limit_that_does_nothing_is_said(self):
        """A game the host holds no rate of ran on at its own with the player's 30 saved, and only the in-game panel's line hinted at it (FIFA 23, reports #4669 and
        #6590): Game settings, the panel, the stats page and one notice in the game say it, in every language of the app"""
        read = lambda n: (JAVA / n).read_text(encoding='utf-8')
        said = re.search(r'String NO_LIMIT = "([^"]+)";', read('FrameRateCaps.java')).group(1)
        self.assertIn('if (Prefs.ownRate(a, id)) cap.status(FrameRateCaps.NO_LIMIT);', read('GameSettings.java'))
        self.assertIn('own ? FrameRateCaps.NO_LIMIT', read('SidePanel.java'))
        game = read('GameActivity.java')
        self.assertIn('return Prefs.ownRate(act, titleId()) ? FrameRateCaps.NO_LIMIT : null;', game)
        note = game[game.index('private void noteOwnRate()'):]
        note = note[:note.index('catch (RuntimeException e)')]
        self.assertLess(note.index('FrameRateCaps.limitIgnored('), note.index('Prefs.ownRate(this, titleId(), '))   # asked before own_rate is written: once a game
        self.assertIn('if (ignored) notice(FrameRateCaps.NO_LIMIT, null, null);', note)
        tables = sorted((REPO / 'android/app/src/main/assets/3decker-nx/i18n').glob('*.tsv'))
        self.assertTrue(tables)
        for t in tables: self.assertIn('\n' + said + '\t', t.read_text(encoding='utf-8'), t.name)

    def test_main_screen_one_reader(self):
        """The main screen's fps_cap is read in one place with one default (FrameCap.GLOBAL_DEFAULT): never a second getInt or contains on the key"""
        prefs = (JAVA / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('FrameCap.globalLimit(g)', prefs)
        self.assertIn('capOf(FrameCap.globalTarget(storedCap(c, null)))', prefs)
        for src in JAVA.glob('*.java'):
            t = src.read_text(encoding='utf-8')
            self.assertNotIn('contains("fps_cap")', t, src.name)
            self.assertNotIn('getInt("fps_cap"', t, src.name)

    def test_switch2_keeps_its_own_file(self):
        """The Switch 2 side (vendored Asterwake, built apart) keeps its caps in its own s2_launcher file in its own model: the move never touches it"""
        s2 = (REPO / 's2/android/app/src/main/java/dev/nxnative/android/Prefs.java').read_text(encoding='utf-8')
        self.assertIn('static SharedPreferences of(Context c) { return open(c, "launcher"); }', s2)
        self.assertIn("S2Dirs.prefs({m.group(1)[:-1] or \"this\"}, \"s2_\" + ", (REPO / 'android/s2lib/import_s2.py').read_text(encoding='utf-8'))
        self.assertNotIn('FrameCap', s2)


if __name__ == '__main__':
    unittest.main()
