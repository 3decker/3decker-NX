"""The save backup before an in-app update (UpdateSaves.java with android/app/src/jvmtest's UpdateSavesJvmTest; UpdateSavesUi runs it on the phone): the
backup's name, which ones stay, the size cap, the .zip. The JVM part is skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/UpdateSaves.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/UpdateSavesJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class UpdateSavesJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.UpdateSavesJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


class Folders(unittest.TestCase):
    def test_dolphin_s_saves(self):
        """Every folder where Dolphin keeps saves, each under its own name in the .zip; Clear data counts the same ones before it deletes them"""
        ui = (SRC.parent / 'UpdateSavesUi.java').read_text(encoding='utf-8')
        clear = (REPO / 'android/app/src/main/java/dev/peanuts/ui/ClearDataPage.java').read_text(encoding='utf-8')
        self.assertIn('UpdateSaves.triforce(l, new File(root, "dolphin/Triforce"));', ui)
        for d in ('dolphin/GC', 'dolphin/Triforce', 'dolphin/Wii/title', 'dolphin/Wii/shared2', 'dolphin/GBA/Saves', 'dolphin/StateSaves'):
            if not d.endswith('Triforce'): self.assertIn(f'new UpdateSaves.Source("{d}/", new File(root, "{d}"))', ui)
            self.assertIn(f'new File(root, "{d.removesuffix("/title").removesuffix("/shared2")}")', clear)
        self.assertNotIn('"dolphin/Load', ui)   # WiiSD.raw: 128 MB when Dolphin makes it, more when the player's own


if __name__ == '__main__':
    unittest.main()
