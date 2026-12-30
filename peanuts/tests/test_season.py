"""The app's seasonal decoration (dev.peanuts.ui.Season on the JVM with android/app/src/jvmtest's SeasonJvmTest, skipped without a JDK; Seasonal draws it):
Christmas from December 1 to January 6, New Year from December 31 to January 2, the year New Year names, the countdown. The checks below read the
sources: the launcher aliases Seasonal switches are in the manifest with their icons, and nothing of it runs in a game."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
UI = APP / 'main/java/dev/peanuts/ui'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='season_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'Season.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/ui/SeasonJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.SeasonJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wiring(unittest.TestCase):
    def test_aliases(self):
        """MainActivity has no launcher filter of its own; Home is on, the two seasons' aliases off, each with its icon in main and in the 3decker-NX overlay"""
        man = (APP / 'main/AndroidManifest.xml').read_text(encoding='utf-8')
        main = man[man.index('android:name=".MainActivity"'):]
        self.assertNotIn('category.LAUNCHER', main[:main.index('/>')])
        launchers = re.findall(r'<activity-alias\s+android:name="([^"]+)"\s+android:targetActivity="\.MainActivity"([^>]*)>', man)
        self.assertEqual([n for n, _ in launchers], ['dev.nxnative.android.Home', 'dev.nxnative.android.HomeChristmas', 'dev.nxnative.android.HomeNewYear'])
        self.assertNotIn('enabled="false"', launchers[0][1])
        src = (UI / 'Season.java').read_text(encoding='utf-8')
        for (name, attrs), icon in zip(launchers[1:], ('xmas', 'newyear')):
            self.assertIn('android:enabled="false"', attrs)
            self.assertIn(f'@mipmap/ic_launcher_{icon}"', attrs)
            self.assertTrue((APP / f'main/res/mipmap-anydpi-v26/ic_launcher_{icon}.xml').is_file())
            self.assertTrue((APP / f'main/res/drawable/ic_launcher_{icon}_foreground.xml').is_file())
            self.assertTrue((APP / f'peanuts/res/drawable/ic_launcher_{icon}_foreground.xml').is_file())
            self.assertIn('"' + name.rsplit('.', 1)[1] + '"', src)
        seasonal = (UI / 'Seasonal.java').read_text(encoding='utf-8')
        self.assertIn('"dev.nxnative.android." + alias', seasonal)
        self.assertIn('PackageManager.DONT_KILL_APP', seasonal)

    def test_icon_waits_for_the_setup_and_outside_pages(self):
        """Android closes the app's task with its alias, and a permission page or picker open in it: the icon asks Season.iconMayChange before it changes,
        the screens that open other apps' pages say so, and any of the app's own in front again ends it"""
        s = (UI / 'Seasonal.java').read_text(encoding='utf-8')
        icon = s[s.index('void icon('):]
        self.assertLess(icon.index('!Season.iconMayChange(PeanutsPrefs.setupDone(c), outside, c.getPackageName(), tops(c))'), icon.index('setComponentEnabledSetting'))
        self.assertIn('onActivityResumed(Activity a) { outside = false; }', s)
        for f in (UI.parents[1] / 'nxnative/android/MainActivity.java', UI.parents[1] / 'nxnative/android/AllGamesActivity.java', UI / 'DriverActivity.java'):
            t = f.read_text(encoding='utf-8')
            self.assertRegex(t, r'void startActivityForResult\(Intent i, int request, android\.os\.Bundle options\) \{\s+super\.startActivityForResult\(i, request, options\);\s+'
                                r'dev\.peanuts\.ui\.Seasonal\.started\(this, i\);', f.name)

    def test_icon_inside_the_safe_zone(self):
        """The phone's icon and the launch screen take the logo at 80 % and only the *_icon overlays, made for the 66 dp safe zone (One UI draws a
        foreground past its mask): every confetti piece's corners and the hats' tips within 132 px of the centre of the 432 px icon"""
        import math
        res = APP / 'peanuts/res/drawable'
        for f in ('ic_launcher_xmas_foreground', 'ic_launcher_newyear_foreground', 'tdx_splash_xmas', 'tdx_splash_newyear'):
            xml = (res / f'{f}.xml').read_text(encoding='utf-8')
            for d in re.findall(r'@drawable/(tdx_season_\w+)', xml):
                self.assertTrue(d.endswith('_icon') or d == 'tdx_season_snow', f'{f}: {d}')
            self.assertEqual(set(re.findall(r'android:(?:left|right|top|bottom)="([\d.]+)dp"', xml)), {'10.8'}, f)
        conf = (APP / 'main/res/drawable/tdx_season_confetti_icon.xml').read_text(encoding='utf-8')
        pieces = re.findall(r'rotation="(\d+)" android:pivotX="(\d+)" android:pivotY="(\d+)"', conf)
        self.assertGreaterEqual(len(pieces), 6)
        for rot, x, y in pieces:
            a, x, y = math.radians(int(rot)), int(x), int(y)
            for dx, dy in ((0, 0), (10, 0), (0, 16), (10, 16)):
                px, py = x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a)
                self.assertLess(math.hypot(px - 216, py - 216) * 0.8, 128, (rot, x, y))
        for f, (cx, cy, r) in (('tdx_season_hat_icon', (278, 40, 15)), ('tdx_season_partyhat_icon', (232, 22, 11))):
            xml = (APP / f'main/res/drawable/{f}.xml').read_text(encoding='utf-8')
            self.assertIn('android:pivotX="216" android:pivotY="112" android:scaleX="0.8" android:scaleY="0.8" android:translateY="30"', xml)
            X, Y = 216 + (cx - 216) * 0.8, 112 + (cy - 112) * 0.8 + 30
            self.assertLess((math.hypot(X - 216, Y - 216) + r * 0.8) * 0.8, 128, f)

    def test_never_in_a_game(self):
        """Home builds the effects; the game's screens and processes never name them"""
        for f in (APP / 'main/java').rglob('*.java'):
            if f.name in ('Seasonal.java', 'SeasonFx.java', 'SeasonCard.java', 'MainActivity.java', 'Themes.java', 'LogoSpark.java', 'LibrarySettings.java', 'NxApp.java'):
                continue
            src = f.read_text(encoding='utf-8', errors='replace')
            self.assertNotIn('SeasonFx', src, f.name)
            self.assertNotIn('Seasonal.home(', src, f.name)
        main = (APP / 'main/java/dev/nxnative/android/MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('buildHome(content); frame.addView(addButton(), addButtonPlace()); dev.peanuts.ui.Seasonal.home(this, frame);', main)
        nx = (APP / 'main/java/dev/nxnative/android/NxApp.java').read_text(encoding='utf-8')
        self.assertIn('if (getPackageName().equals(Application.getProcessName())) dev.peanuts.ui.Seasonal.install(this);', nx)

    def test_ui_rules(self):
        for f in (UI / 'Season.java', UI / 'Seasonal.java', UI / 'SeasonFx.java', APP / 'main/java/dev/nxnative/android/SeasonCard.java'):
            src = f.read_text(encoding='utf-8')
            strings = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', src))
            for bad in ('·', '•', ' - ', '–', '—', '!', '…'):
                self.assertNotIn(bad, strings, f'{f.name}: {bad!r} in its text')


if __name__ == '__main__':
    unittest.main()
