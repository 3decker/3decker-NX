"""SaveLockWait.java: a game start that finds its save's lock held by another process (the launcher's automatic backup after a program switch) waits for it
and takes it once it is free; a lock held past the wait still refuses the start. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SaveLockWaitJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Wait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.classes = Path(cls.tmp.name) / 'c'
        javarun.run(['javac', '-d', str(cls.classes), str(SRC / 'SaveStore.java'), str(SRC / 'CopyTree.java'), str(SRC / 'SaveLockWait.java'), str(TEST)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def java(self, *args, **kw):
        return ['java', '-cp', str(self.classes), 'dev.nxnative.android.SaveLockWaitJvmTest', *map(str, args)]

    def run_case(self, name, hold_ms, wait_ms):
        save = Path(self.tmp.name) / name / 'saves/010049900F546000'
        save.mkdir(parents=True)
        h = javarun.Popen(self.java('hold', save, hold_ms), stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(h.stdout.readline().strip(), 'held')
            r = javarun.run(self.java('wait', save, wait_ms), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            word, ms = r.stdout.split()
            return word, int(ms)
        finally:
            h.wait()
            h.stdout.close()

    def test_free_then_taken(self):
        word, ms = self.run_case('free', 1500, 10000)
        self.assertEqual(word, 'got')
        self.assertGreaterEqual(ms, 500, 'it waited for the holder')
        self.assertLess(ms, 9000, 'and took the lock once it was free, not at the end of the wait')

    def test_still_held_refused(self):
        word, ms = self.run_case('held', 6000, 1000)
        self.assertEqual(word, 'refused')
        self.assertGreaterEqual(ms, 900)

    def test_free_at_once(self):
        save = Path(self.tmp.name) / 'none/saves/x'
        save.mkdir(parents=True)
        r = javarun.run(self.java('wait', save, 5000), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        word, ms = r.stdout.split()
        self.assertEqual(word, 'got')
        self.assertLess(int(ms), 1000)


if __name__ == '__main__':
    unittest.main()
