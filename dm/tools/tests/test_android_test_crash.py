"""DM_TEST_CRASH (TestCrash.java of both launchers, nxlaunch.c) is the test app's alone: the released app drops the player's line in both engines, 3decker-NX's test app takes it
without saying it did not, and a line the readiness check left in the process's environment does not count. The JVM part is skipped without a JDK."""   # 3DECKER-NX
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
MAIN = 'app/src/main/java/dev/nxnative/android/'
TREES = {'s1': REPO / 'android', 's2': REPO / 's2/android'}
RUN = '''package dev.nxnative.android;
import java.util.*;
public final class T {
    public static void main(String[] a) {
        %s
    }
    static void drop(String what, boolean test) {
        List<String> l = new ArrayList<>(List.of("DM_FS=1", "DM_TEST_CRASH=native", "DM_TEST_CRASH_X=1", "DM_TEST_CRASH=java"));
        System.out.println(what + " " + TestCrash.dropOutsideTest(test, l) + " " + String.join("|", l));
    }
}
'''
CALLS = {'s1': 'drop("released", false); drop("test", true);',
         's2': 'for (String id : new String[] {"dev.threedecker.nx", "dev.threedecker.nx.test", "dev.threedecker.nx.test.v21", "dev.threedecker.nx.tester"}) drop(id, TestCrash.testApp(true, id)); '
               'drop("none", TestCrash.testApp(true, null)); drop("bring-up", TestCrash.testApp(false, "dev.nxnative.android"));'}
DROPPED, TAKEN = 'true DM_FS=1|DM_TEST_CRASH_X=1', 'false DM_FS=1|DM_TEST_CRASH=native|DM_TEST_CRASH_X=1|DM_TEST_CRASH=java'
WANT = {'s1': {'released': DROPPED, 'test': TAKEN},
        's2': {'dev.threedecker.nx': DROPPED, 'dev.threedecker.nx.test': TAKEN, 'dev.threedecker.nx.test.v21': TAKEN, 'dev.threedecker.nx.tester': DROPPED, 'none': DROPPED, 'bring-up': TAKEN}}


class Crash(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_who_takes_it(self):
        for k, root in TREES.items():
            with self.subTest(k), tempfile.TemporaryDirectory() as tmp:
                t = Path(tmp); (t / 'T.java').write_text(RUN % CALLS[k], encoding='utf-8')
                javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(t / 'c'), str(root / MAIN / 'TestCrash.java'), str(t / 'T.java')], check=True, capture_output=True, text=True)
                r = javarun.run(['java', '-cp', str(t / 'c'), 'dev.nxnative.android.T'], check=True, capture_output=True, text=True)
                self.assertEqual(dict(l.split(' ', 1) for l in r.stdout.splitlines()), WANT[k])

    def test_the_start_asks(self):
        for k, want in (('s1', 'TestCrash.dropOutsideTest(BuildConfig.NX_TEST, user)'), ('s2', 'TestCrash.dropOutsideTest(TestCrash.testApp(BuildConfig.NX_PLAY, BuildConfig.APPLICATION_ID), user)')):
            with self.subTest(k):
                s = (TREES[k] / MAIN / 'GameActivity.java').read_text(encoding='utf-8')
                self.assertEqual(s.count(want), 1); self.assertLess(s.index(want), s.index('env.addAll(user);'), 'dropped before the lines go to the game')

    def test_only_the_starts_own_lines_count(self):
        for k, root in TREES.items():
            with self.subTest(k):
                s = (root / 'app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8')
                s = s[s.index('Native_start('):]; clear = s.index('unsetenv("DM_TEST_CRASH")')
                self.assertLess(clear, s.index('setenv(kv, eq + 1, 1)')); self.assertLess(s.index('setenv(kv, eq + 1, 1)'), s.index('getenv("DM_TEST_CRASH")'))


if __name__ == '__main__':
    unittest.main()
