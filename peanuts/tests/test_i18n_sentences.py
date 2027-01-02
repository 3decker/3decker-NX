"""3DECKER-NX: a {} row of a language's table ("Preparing {}", "On {}") never takes an English sentence the table does not have, in any language (LangTextJvmTest): tried
with every text of the game history, which reaches the languages without a text of their own in English, and with every game's name, which must still fit."""
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
import javarun   # noqa: E402
from test_android_hud import jar   # noqa: E402

MAIN = ROOT / 'android/app/src/main'


def split(text):
    """HistoryStore.split: the title and the rest"""
    at = min([i for i in (text.find(': '), text.find('. ')) if i >= 0], default=-1)
    if not 12 <= at <= 110:
        return [text]
    rest = text[at + 2:].strip()
    return [text[:at] + ('.' if text[at] == '.' else ''), rest[:1].upper() + rest[1:]]


class Sentences(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
    def test_history_and_names(self):
        ui = MAIN / 'java/dev/peanuts/ui'
        h = json.loads((MAIN / 'assets/3decker-nx/history.json').read_text(encoding='utf-8'))
        texts = [t for e in h['entries'] if e['text'].get('en') for t in [e['text']['en'], *split(e['text']['en'])]]
        self.assertGreater(len(texts), 2000)
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / 'history.txt').write_text('\n'.join(dict.fromkeys(t.replace('\n', '\\n') for t in texts)), encoding='utf-8')
            (d / 'names.txt').write_text('\n'.join(sorted({g['name'].strip() for g in h['games'].values()})), encoding='utf-8')
            srcs = [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java', '../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java')] + [ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/LangTextJvmTest.java']
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', str(d), *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            tables = sorted((MAIN / 'assets/3decker-nx/i18n').glob('*.tsv'))
            self.assertEqual(len(tables), 9)
            r = javarun.run(['java', '-cp', str(d) + os.pathsep + str(jar()), 'dev.peanuts.ui.LangTextJvmTest', str(d / 'history.txt'), str(d / 'names.txt'), *map(str, tables)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    @unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
    def test_english_on_screen(self):
        """3DECKER-NX: english.tsv as the app shows it: the code's build as prepare, and nothing else of the English changed"""
        ui = MAIN / 'java/dev/peanuts/ui'
        srcs = [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java', '../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java')] + [ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/LangEnglishJvmTest.java']
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', d + os.pathsep + str(jar()), 'dev.peanuts.ui.LangEnglishJvmTest', str(MAIN / 'assets/3decker-nx/english.tsv')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_dates_and_parts_at_the_source(self):
        """3DECKER-NX: no page writes a month in English or in the phone's language by itself, and the DLC card, the companion's line and the Folders sheet fill whole sentences of the tables"""
        J = MAIN / 'java/dev'
        src = {f: (J / f).read_text(encoding='utf-8') for f in ('peanuts/ui/KitsUi.java', 'peanuts/ui/CompanionVersions.java', 'peanuts/ui/BuildsPage.java', 'peanuts/ui/BottomPanel.java',
                                                                'peanuts/ui/PcBar.java', 'peanuts/ui/GameSheet.java', 'nxnative/android/UnsentOffer.java', 'nxnative/android/DefaultSaves.java',
                                                                'nxnative/android/Folders.java')}
        for f in ('peanuts/ui/KitsUi.java', 'peanuts/ui/CompanionVersions.java'):
            self.assertIn('Lang.day(', src[f], f)
            self.assertNotIn('DateTimeFormatter', src[f], f)
        self.assertIn('Lang.locale(a))', src['peanuts/ui/BuildsPage.java'])
        for f in ('peanuts/ui/BuildsPage.java', 'peanuts/ui/BottomPanel.java', 'peanuts/ui/PcBar.java', 'nxnative/android/UnsentOffer.java', 'nxnative/android/DefaultSaves.java'):
            self.assertIn('Lang.date(', src[f], f)
        sheet, folders = src['peanuts/ui/GameSheet.java'], src['nxnative/android/Folders.java']
        for old in ('dlcAll + " found"', '", not installed"', '"Left out: "', '" Left out: "'): self.assertNotIn(old, sheet)
        self.assertIn('Lang.format(a, "Found: {}", dlcAll)', sheet)
        for old in ('" (picked)"', '" (default: ', '"Shader library "'): self.assertNotIn(old, folders)

    def test_wiring(self):
        """The history's texts are shown whole, and every text of a page gets its numbers in order (styled lines too: the time played on the game's page)"""
        card = (MAIN / 'java/dev/nxnative/android/HistoryCard.java').read_text(encoding='utf-8')
        self.assertEqual(len(re.findall(r'Lang\.made\(a, (?:tb\[0\]|rest)\)', card)), 3)
        self.assertNotRegex(card, r'Ui\.text\(a, (?:tb\[0\]|rest),')
        self.assertIn('measuredText(t.getText()); if (m != null) t.setText(m);', (MAIN / 'java/dev/peanuts/ui/Rtl.java').read_text(encoding='utf-8'))

    def test_cheat_chip_in_its_width(self):
        """The cheat rows of the in-game tab are set twice a second: in the app's language at once, or the chip keeps the width of its English word"""
        tab = (MAIN / 'java/dev/peanuts/mods/ModsTab.java').read_text(encoding='utf-8')
        self.assertIn('say(b.chip, CheatStatus.chip(', tab)
        self.assertNotRegex(tab, r'b\.(?:chip|desc)\.setText\((?:CheatStatus|b\.field)')


if __name__ == '__main__':
    unittest.main()
