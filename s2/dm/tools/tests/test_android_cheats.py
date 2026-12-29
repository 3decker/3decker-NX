"""The launcher's cheats (Cheats.java with android/app/src/jvmtest's CheatsJvmTest): the parse against the host's rules, the Game settings › Cheats switch (off: no
DM_CHEATS, no panel rows), the import's build gate, the merge's naming, a start's merged folder, the export / import zip; and the wiring from the panel to the host
(Native.cheatSet → nxlaunch.c → hle_cheats.c nxhost_cheat_set). The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/CheatsJvmTest.java'
OOT = REPO / 'dm/games/0400486024DEC000/cheats/E0F3CCFAF50065AE.txt'


class Wiring(unittest.TestCase):
    def test_panel_reaches_the_host(self):
        self.assertIn('nxhost_cheat_set', (REPO / 'dm/host/hle_cheats.c').read_text(encoding='utf-8'))
        self.assertIn('Native_cheatSet', (REPO / 'android/app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8'))
        self.assertIn('native int cheatSet', (SRC / 'Native.java').read_text(encoding='utf-8'))
        self.assertIn('Native.cheatSet', (SRC / 'SidePanel.java').read_text(encoding='utf-8'))

    def test_the_panel_shows_what_the_host_says(self):   # 3DECKER-NX
        launch, native, panel, game = ((p).read_text(encoding='utf-8') for p in (REPO / 'android/app/src/main/cpp/nxlaunch.c', SRC / 'Native.java', SRC / 'SidePanel.java', SRC / 'GameActivity.java'))
        for name in ('cheatStatusUtf8', 'cheatsReload'): self.assertIn(f'Java_dev_nxnative_android_s2_Native_{name}(', launch)
        self.assertIn('private static native byte[] cheatStatusUtf8();', native)
        self.assertIn('static native int cheatsReload();', native)
        self.assertIn('Native.cheatsReload()', game)
        self.assertIn('Cheats.status(Native.cheatStatus())', panel)
        self.assertIn('cheatStates();', panel[panel.index('private void refresh()'):])   # live, while the section shows
        tap = panel[panel.index('b.setOnCheckedChangeListener'):]
        self.assertLess(tap.index('if (cheatsPainting) return;'), tap.index('Prefs.cheatOn('))   # a box set from the host's state does not change the player's choice
        self.assertIn('cheatNotTaken(e.key);', tap)

    def test_the_reasons_are_translated(self):   # 3DECKER-NX: given to S2Hooks.t as a variable, so test_ui_strings does not see them
        src = (SRC / 'Cheats.java').read_text(encoding='utf-8')
        why = src[src.index('NOT_HERE = '):src.index('static String stamp(')]
        texts = [t for t in re.findall(r'"([^"]*)"', why) if ' ' in t]
        self.assertEqual(len(texts), 8, texts)
        tables = REPO.parent / 'android/app/src/main/assets/3decker-nx/i18n'
        if not tables.is_dir(): self.skipTest("the app's i18n tables are in the repository this module lives in")
        for t in sorted(tables.glob('*.tsv')):
            rows = {ln.split('\t')[0] for ln in t.read_text(encoding='utf-8').splitlines()}
            self.assertEqual([x for x in texts if x not in rows], [], t.name)

    def test_profile_column(self):
        self.assertIn("tsvRows(game, 'cheats')", (REPO / 'android/app/build.gradle').read_text(encoding='utf-8'))
        self.assertIn('p.cheats', (SRC / 'Profile.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_cheats(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), str(SRC / 'Cheats.java'), str(SRC / 'Json.java'), str(TEST)],
                           check=True, capture_output=True, text=True)
            (d / 'work').mkdir()
            r = subprocess.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.CheatsJvmTest', str(d / 'work'), str(OOT)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
