"""The save backup before an in-app update (UpdateSaves.java with android/app/src/jvmtest's UpdateSavesJvmTest; UpdateSavesUi runs it on the phone): the
backup's name, which ones stay, the size cap, the .zip. The JVM part is skipped without a JDK."""
import re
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

    def test_import_save_knows_the_copy(self):
        """Import save refuses the whole copy by its folders (SaveZip.updateCopy): every folder UpdateSavesUi writes is one it knows, on both sides, and both say so before a restore"""
        ui = (SRC.parent / 'UpdateSavesUi.java').read_text(encoding='utf-8')
        new = re.search(r'for \(String d : new String\[\] \{("saves", "states", "resume", "system/[^}]*)\}', ui).group(1)
        kinds = {d.split('/')[0] for d in re.findall(r'"([^"]+)"', new)} | set(re.findall(r'd\.getName\(\) \+ "/(\w+)/"', ui))
        pairs = {m for m in re.findall(r'"(switch2?|dolphin|cemu)/([\w-]+)/', ui)}
        self.assertGreater(len(pairs), 10)
        keys = set(re.findall(r'CONSOLE = "(\w+)"', ''.join((REPO / f'android/app/src/main/java/dev/nxnative/android/{n}.java').read_text(encoding='utf-8') for n in ('Nds', 'Nes', 'Snes', 'Sega', 'Ps1', 'Dc', 'Psp')))) | {'gba', 'n64'}
        small = (REPO / 'android/app/src/main/java/dev/nxnative/android/SmallFiles.java').read_text(encoding='utf-8')
        keys |= {re.search(rf'\b{n} = "(\w+)"', small).group(1) for n in ('WS', 'NGP', 'LYNX', 'PCE', 'PS2', 'SATURN', 'X360')}
        for base in ('android', 's2/android'):
            z = (REPO / base / 'app/src/main/java/dev/nxnative/android/SaveZip.java').read_text(encoding='utf-8')
            table = {r[0]: set(r[1:]) for r in (re.findall(r'"([^"]+)"', x) for x in re.findall(r'\{("[^{}]*)\}', z[z.index('String[][] COPY = '):z.index('String[] COPY_CONSOLES')]))}
            for top, d in pairs: self.assertIn(d, table[top], base)
            self.assertEqual(set(re.findall(r'"(\w+)"', re.search(r'COPY_CONSOLES = (.*);', z).group(1))), keys, base)
            self.assertLessEqual(kinds, set(re.findall(r'"(\w+)"', re.search(r'COPY_CONSOLE = (.*);', z).group(1))), base)
            save = (REPO / base / 'app/src/main/java/dev/nxnative/android/SaveUi.java').read_text(encoding='utf-8')
            self.assertIn('SaveZip.UPDATE_COPY.equals(err)', save)
            self.assertRegex(save, r'SaveZip\.games\(from, app, g\.titleId\) > 1')   # this game's own folder by its own IDs
            self.assertIn('SaveZip.backupOf(from, Folders.save(a, g), app, g.titleId)', save)   # and its own backup


if __name__ == '__main__':
    unittest.main()
