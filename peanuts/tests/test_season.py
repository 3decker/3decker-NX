"""The app's seasonal decoration (dev.peanuts.ui.Season on the JVM with android/app/src/jvmtest's SeasonJvmTest, skipped without a JDK; Seasonal draws it):
Christmas from December 1 to January 6, New Year from December 31 to January 2, the year New Year names, the countdown. The checks below read the
sources: the launcher aliases Seasonal switches are in the manifest with their icons, and nothing of it runs in a game."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
UI = APP / 'main/java/dev/peanuts/ui'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='season_') as t:
            subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'Season.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/ui/SeasonJvmTest.java')], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.ui.SeasonJvmTest'], capture_output=True, text=True)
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
