"""3DECKER-NX: Preparing shaders. The time left (PrepEta.java, on the JVM; skipped without a JDK), and the engines' preparing threads: they wait in the background, the
saves of a large cache are spaced out, and a waiting thread does not mark programs as made that are not."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # run as a script with python -I
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
UI = 'java/dev/peanuts/ui'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_eta(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-d', t, str(REPO / 'android/app/src/main' / UI / 'PrepEta.java'),
                             str(REPO / 'android/app/src/jvmtest' / UI / 'PrepEtaJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.PrepEtaJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Engine(unittest.TestCase):
    def test_both_engines(self):
        for e in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=e):
                s = (REPO / 'dm/gfx' / e / 'vka_pso.c').read_text(encoding='utf-8')
                main = s[s.index('static void *pp_main(void *a) {'):]
                main = main[:main.index('\n}\n')]
                self.assertLess(main.index('pp_hold(me);'), main.index('atomic_fetch_add(&g_pp_next, 1)'), 'held before it takes a program')
                hold = s[s.index('static void pp_hold(int me) {'):]
                hold = hold[:hold.index('\n}\n')]
                self.assertIn('while (!atomic_load(&g_pp_skip))', hold, 'Play anyway ends the wait')
                self.assertRegex(hold, r'if \(held\) atomic_store\(&g_pp_cur\[me\], atomic_load\(&g_pp_next\)\)')
                prep = s[s.index('static void pp_prepare(void) {'):]
                prep = prep[:prep.index('\n}\n')]
                self.assertTrue(re.search(r'now_ns\(\) - last > every', prep))


if __name__ == '__main__':
    unittest.main()
