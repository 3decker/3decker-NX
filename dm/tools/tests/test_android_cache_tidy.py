"""CacheTidy.java: a game's old pipeline caches go (an old generation, another driver's unused for 45 days); the newest of each kind, the lists and
other files stay. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/CacheTidy.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/CacheTidyJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Tidy(unittest.TestCase):
    def test_what_stays(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'c'), str(SRC), str(TEST)], check=True)
            (t / 'game').mkdir()
            r = javarun.run(['java', '-cp', str(t / 'c'), 'dev.nxnative.android.CacheTidyJvmTest', str(t / 'game')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = [l.split('\t') for l in r.stdout.splitlines()]
            left = [v for k, v in lines if k == 'left']
            self.assertEqual(left, ['guest_vk_pipelines-turnip.bin', 'save.dat', 'vk_pipelines-fp0.bin', 'vk_pipelines-oq-fp0.bin', 'vk_pipelines-oq-fp0.bin.d001',
                                    'vk_pipelines-oq-fp0.bin.d002', 'vk_pipelines-qcom-fp0.bin', 'vk_pipelines.keys'])
            self.assertEqual(dict(lines)['freed'], str(4 * 1024))


if __name__ == '__main__':
    unittest.main()
