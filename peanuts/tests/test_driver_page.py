"""Settings › GPU driver as a Peanuts page (dev.peanuts.ui.DriverActivity): which Adreno a driver file is made for (DriverMatch, on the JVM with
android/app/src/jvmtest's DriverMatchJvmTest; skipped without a JDK), and the wiring: the two hooks in MainActivity and the manifest entry, every
install through upstream's GpuDriver.install (DriverPort), no network before a source's page opens."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
UI = REPO / 'android/app/src/main/java/dev/peanuts/ui'
MAIN = REPO / 'android/app/src/main/java/dev/nxnative/android/MainActivity.java'
MANIFEST = REPO / 'android/app/src/main/AndroidManifest.xml'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Match(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='drivermatch_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'DriverMatch.java'), str(UI / 'MaliDriver.java'),
                            str(REPO / 'android/app/src/jvmtest/java/dev/peanuts/ui/DriverMatchJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.DriverMatchJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Advice(unittest.TestCase):
    """3DECKER-NX: DriverAdvice, the driver recommended for the phone's GPU"""
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='driveradvice_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'DriverAdvice.java'),
                         str(REPO / 'android/app/src/jvmtest/java/dev/peanuts/ui/DriverAdviceJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.DriverAdviceJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Own(unittest.TestCase):
    """3DECKER-NX: OwnDriver, the project's own test driver among the app's releases, on GitHub's recorded answer"""
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='owndriver_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'OwnDriver.java'), str(UI / 'DriverAdvice.java'), str(UI.parent / 'ctl/Json.java'),
                         str(REPO / 'android/app/src/jvmtest/java/dev/peanuts/ui/OwnDriverJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.OwnDriverJvmTest', str(REPO / 'android/app/src/jvmtest/github-releases-turnip.json')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wiring(unittest.TestCase):
    def test_own_driver(self):
        """3DECKER-NX: the own driver is a source of its own, first on Adreno and in no other list; its lookup asks for its tags, not the releases' first page"""
        fetch = MAIN.with_name('DriverFetch.java').read_text(encoding='utf-8')
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        own = (UI / 'OwnDriver.java').read_text(encoding='utf-8')
        self.assertIn('if (!dev.peanuts.ui.OwnDriver.offered(gpu)) return REPOS;', fetch)
        self.assertNotIn('"3decker/3decker-NX"', fetch)
        self.assertIn('return DriverFetch.sources(gpu());', (UI / 'DriverPort.java').read_text(encoding='utf-8'))
        self.assertIn('/git/matching-refs/tags/turnip-', own)
        self.assertIn('repo.equals(OwnDriver.REPO) ? ownReleases() : releases(repo)', page)
        self.assertIn('a.sha256 = f.sha256;', page)
        i18n = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
        texts = re.findall(r'(?:LABEL|ABOUT|GAMES) = "([^"]+)"|new Advice\(\w+, "([^"]+)"', own)
        self.assertEqual(len(texts), 8)
        for f in sorted(i18n.glob('*.tsv')):
            rows = {l.split('\t')[0] for l in f.read_text(encoding='utf-8').splitlines()}
            for a, b in texts:
                self.assertIn(a or b, rows, f.name)
            self.assertIn('New date available: {}', rows, f.name)

    def test_advice_never_picks(self):
        """3DECKER-NX: the advice is only said: nothing but a tap stores a driver, and a driver the player picked (the phone's own too) ends the First steps' driver row"""
        nx = MAIN.parent
        for f in (UI / 'DriverAdvice.java', nx / 'FirstSteps.java'):
            self.assertNotRegex(f.read_text(encoding='utf-8'), r'GpuDriver\.(select|choice)\(|putString', f.name)
        self.assertIn('boolean driver = GpuDriver.chosen(a) || driverAdvised(a);', (nx / 'FirstSteps.java').read_text(encoding='utf-8'))
        self.assertIn('Prefs.of(c).contains("gpu_driver")', (nx / 'GpuDriver.java').read_text(encoding='utf-8'))

    def test_setup_names_the_driver_in_use(self):
        """3DECKER-NX: the setup's driver step and its lower-screen rows name the driver in use, never the advised one in its place (another Turnip can be the one in use)"""
        page = (UI / 'SetupPage.java').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'"In use: " \+ ([^,]+),', page), ['driverInUse(a)'])
        self.assertNotRegex(page, r'"(The advised one|Advised one)"')
        self.assertIn('{"Now", driverInUse(a)}', page)
        self.assertIn('{"Graphics driver", st.driver ? driverInUse(a) : "Later"}', page)
        self.assertIn('FirstSteps.driverInUse(a);', page)
        self.assertRegex(page, r'private static String signature\([^}]*FirstSteps\.driverInUse\(a\)')
        self.assertIn('GpuDriver.Info i = GpuDriver.selected(c);', MAIN.with_name('FirstSteps.java').read_text(encoding='utf-8'))

    def test_a_games_own_advice_reaches_the_player(self):
        """3DECKER-NX: the game's driver page and the notice before a report ask for the game's advice; Switch 2's driver page and notice say none (too few reports)"""
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        self.assertRegex(page, r'FirstSteps\.advice\(this, gameTitleId\);')
        self.assertRegex(MAIN.with_name('FirstSteps.java').read_text(encoding='utf-8'), r'DriverAdvice\.advise\([^;]*NX_FLAVOR, titleId\);')
        self.assertIn('if (console != null) { consoleMain(); return; }', page)
        self.assertIn('s2 ? null : FirstSteps.advice(a, id);', MAIN.with_name('FeedbackFlow.java').read_text(encoding='utf-8'))

    def test_every_advised_source_is_listed(self):
        """3DECKER-NX: a source the advice opens is in DriverFetch's list, and both lists of a release's files leave out what the app cannot load"""
        advice = (UI / 'DriverAdvice.java').read_text(encoding='utf-8')
        fetch = MAIN.with_name('DriverFetch.java').read_text(encoding='utf-8')
        repos = re.findall(r'(?:PURPLE|STEVEN|KIMCHI|RADV) = "([^"]+)"', advice)
        self.assertEqual(len(repos), 4)
        for r in repos:
            self.assertIn('{"' + r + '", ', fetch)
        self.assertIn('DriverMatch.loads(n)', fetch)
        self.assertIn('DriverMatch.loads(n)', (UI / 'DriverActivity.java').read_text(encoding='utf-8'))

    def test_hooks(self):
        main = MAIN.read_text(encoding='utf-8')
        hooks = [l for l in main.splitlines() if 'DriverActivity.open(this)' in l]
        self.assertEqual(len(hooks), 2, 'the Settings row and the Readiness check open the page')
        for l in hooks:
            self.assertIn('PEANUTS', l)
        self.assertNotIn('GpuDriver.dialog(this, PICK_DRIVER)', main)
        self.assertRegex(MANIFEST.read_text(encoding='utf-8'), r'<activity android:name="dev\.peanuts\.ui\.DriverActivity"[^\n]*android:exported="false"[^\n]*PEANUTS')

    def test_installs_through_upstream(self):
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        self.assertNotIn('ZipInputStream', page)
        self.assertNotIn('ZipFile', page)
        self.assertIn('DriverPort.install(', page)
        port = (UI / 'DriverPort.java').read_text(encoding='utf-8')
        self.assertIn('GpuDriver.install(c, ', port)

    def test_game_uses_shared_page_and_scopes_both_install_paths(self):
        settings = MAIN.with_name('GameSettings.java').read_text(encoding='utf-8')
        self.assertIn('DriverActivity.openForGame(a, g.titleId, g.name)', settings)
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        for wiring in ('DriverPort.gameChoice(c, gameTitleId, value)', 'select(this, d, useDefault)', 'select(c, d, false)'):
            self.assertIn(wiring, page)

    def test_network_only_from_a_source(self):
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        # releases(...) is read in load(), which only a source's page calls; a download only from a file's Install
        self.assertEqual(re.findall(r'\bload\(', page).count('load('), 2, 'load() is defined once and called once')
        self.assertIn('if (r == null || System.currentTimeMillis() - r.at > CACHE_MS) { load(repo);', page)

    def test_file_and_download_share_one_install_guard(self):
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        for signature in ('private void installFile(', 'private void download('):
            method = page[page.index(signature):]
            self.assertRegex(method, r'\{\s*if \(installing\) return;\s*installing = true;')
        self.assertEqual(page.count('installFinished();'), 2)


if __name__ == '__main__':
    unittest.main()
