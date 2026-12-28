"""The launcher's one folder copy (CopyTree.java with android/app/src/jvmtest's CopyTreeJvmTest): a file already there replaced, kept or refused; links followed,
skipped or refused; the time kept; the count. Its callers use it and keep no copy of their own. The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java'
SRC = JAVA / 'dev/nxnative/android/CopyTree.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/CopyTreeJvmTest.java'
CALLERS = ['dev/nxnative/android/GameActivity.java', 'dev/nxnative/android/SaveStore.java',
           'dev/nxnative/android/SavesFolder.java', 'dev/peanuts/mods/ModImporter.java']


class Callers(unittest.TestCase):
    def test_no_own_copy(self):
        for c in CALLERS:
            s = (JAVA / c).read_text(encoding='utf-8')
            self.assertIn('CopyTree()', s, c)
            self.assertNotIn('walkFileTree', s, c)
            self.assertNotRegex(s, r'Files\.copy\([^;]*COPY_ATTRIBUTES', c)   # FUSE /sdcard keeps no xattrs or owners
        s = (JAVA / 'dev/nxnative/android/Folders.java').read_text(encoding='utf-8')   # copies a picked save through SavePick.copy since bfd3f0caf
        self.assertIn('SavePick.copy(from, to);', s)
        self.assertNotIn('walkFileTree', s); self.assertNotIn('Files.copy(', s)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CopyTreeJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.CopyTreeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
