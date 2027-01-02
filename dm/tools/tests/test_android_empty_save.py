"""A save folder with only empty folders is no save (Switch 1 and Switch 2): no copy with nothing in it is made, and an empty one never takes the place of one with a save. The JVM part
runs each side's own SaveStore (EmptySaveJvmTest); the copy before an update is in test_android_updatesaves.py. The wiring: who asks whether there is a save, and who deletes copies."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
NX = 'app/src/main/java/dev/nxnative/android'
ONE, TWO = REPO / 'android' / NX, REPO / 's2/android' / NX
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/EmptySaveJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def run_it(self, side):
        with tempfile.TemporaryDirectory(prefix='emptysave_') as t:
            Path(t, 'd').mkdir()
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), str(side / 'SaveStore.java'), *(str(side / n) for n in ('CopyTree.java',) if (side / n).is_file()), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.EmptySaveJvmTest', str(Path(t, 'd'))], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])

    def test_switch_1(self): self.run_it(ONE)
    def test_switch_2(self): self.run_it(TWO)


class Wiring(unittest.TestCase):
    def test_a_save_is_one_with_a_file(self):
        for f in (ONE / 'SaveUi.java', TWO / 'VersionSave.java'):
            body = re.search(r'static boolean hasSave\(File save\) \{(.*?)\n    \}', f.read_text(encoding='utf-8'), re.S).group(1)
            self.assertIn('SaveStore.holdsFiles(p)', body, f)
            self.assertIn('catch', body, f)   # one that cannot be read is not "no save"
        self.assertIn('return VersionSave.hasSave(save);', (TWO / 'SaveUi.java').read_text(encoding='utf-8'))

    def test_what_deletes_copies_leaves_the_empty_ones_out(self):
        for side in (ONE, TWO):
            self.assertIn('SaveStore.beyond(dir, SUFFIX, KEEP)', (side / 'AutoBackup.java').read_text(encoding='utf-8'))
        guard = (ONE / 'SaveGuard.java').read_text(encoding='utf-8')
        self.assertIn('if (b.files > 0 && b.name.endsWith(SUFFIX)) guard.add(b);', guard)

    def test_no_save_is_still_said_as_such(self):   # the running game's own copies tell it by these words
        for f in ('InGamePanel.java', 'SaveGuard.java', 'SaveStates.java'):
            self.assertIn('contains("no save folder")', (ONE / f).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
