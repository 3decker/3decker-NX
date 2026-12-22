"""Recorded smoke-test routes in the launcher (SmokeRoute.java with android/app/src/jvmtest's SmokeRouteJvmTest; peanuts-docs/development/android/ROUTES.md): the test app passes
DM_PAD_ROUTE=<files>/routes/<title ID>.route when the file is there; the released app never passes one and drops a DM_PAD_ROUTE line of the player's. The JVM part is skipped
without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src'
SRC = JAVA / 'main/java/dev/nxnative/android/SmokeRoute.java'
TEST = JAVA / 'jvmtest/java/dev/nxnative/android/SmokeRouteJvmTest.java'
GAME = JAVA / 'main/java/dev/nxnative/android/GameActivity.java'


class Sources(unittest.TestCase):
    def test_game_start_is_gated_on_the_test_app(self):
        s = GAME.read_text(encoding='utf-8')
        self.assertIn('SmokeRoute.dropOutsideTest(BuildConfig.NX_TEST, user)', s)
        self.assertIn('SmokeRoute.line(BuildConfig.NX_TEST, files, id)', s)
        self.assertNotIn('SmokeRoute.line(testApp()', s, 'testApp() is true in every build')
        body = s[s.index('SmokeRoute.dropOutsideTest'):]
        self.assertLess(body.index('SmokeRoute.line'), body.index('env.addAll(user);'), 'the route line is set before the player\'s lines are added')

    def test_switch_is_listed(self):
        self.assertIn('\nDM_PAD_ROUTE\t', (REPO / 'peanuts-docs/reference/env_switches.tsv').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Route(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='smokeroute_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), str(SRC), str(TEST)], check=True, capture_output=True, text=True)
        cls.files = cls.tmp / 'files'
        (cls.files / 'routes').mkdir(parents=True)
        (cls.files / 'routes/0100EA80032EA000.route').write_text('20 press A\n', encoding='utf-8', newline='')

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.SmokeRouteJvmTest', *a], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.rstrip('\n').split(' ', 1)[1]

    def test_line(self):
        route = self.files / 'routes' / '0100EA80032EA000.route'
        self.assertEqual(self.java('line', '1', str(self.files), '0100EA80032EA000'), f'DM_PAD_ROUTE={route}')
        self.assertEqual(self.java('line', '1', str(self.files), '0100ea80032ea000'), f'DM_PAD_ROUTE={route}', 'a lower-case title id finds the upper-case file')
        self.assertEqual(self.java('line', '0', str(self.files), '0100EA80032EA000'), 'none', 'the released app never reads a route')
        self.assertEqual(self.java('line', '1', str(self.files), '01006A800016E000'), 'none', 'no file, no route')

    def test_drop(self):
        self.assertEqual(self.java('drop', '0', 'DM_PAD_ROUTE=/x.route', 'DM_FS=1'), 'true DM_FS=1')
        self.assertEqual(self.java('drop', '1', 'DM_PAD_ROUTE=/x.route', 'DM_FS=1'), 'false DM_PAD_ROUTE=/x.route|DM_FS=1')
        self.assertEqual(self.java('drop', '0', 'DM_FS=1'), 'false DM_FS=1')


if __name__ == '__main__':
    unittest.main()
