"""3DECKER-NX: Help chat on the phone (dev.peanuts.ui.HelpList, HelpAsk; docs: peanuts-docs/reference/help-chat.md). The list and its finder on the JVM
(HelpListJvmTest: every answer opens a row that exists, every table has it, players' ways to ask reach it, an unknown question gets none; skipped without a
JDK), and what the source promises: nothing sent or kept, no place to get games, the row and both searches wired."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402

APP = REPO / 'android/app/src'
JAVA = APP / 'main/java/dev'
UI = JAVA / 'peanuts/ui'
ASSETS = APP / 'main/assets/3decker-nx'
LIST = (UI / 'HelpList.java').read_text(encoding='utf-8')
ASK = (UI / 'HelpAsk.java').read_text(encoding='utf-8')
S = r'"((?:[^"\\]|\\.)*)"'
ENTRIES = re.findall(r'^            e\(' + S + r', (null|"\w+"), (null|' + S + r'),\s+' + S + r',\s+' + S + r'\)', LIST, re.M)


class Jvm(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        langs = ','.join(sorted(p.stem for p in (ASSETS / 'i18n').glob('*.tsv')))
        with tempfile.TemporaryDirectory(prefix='helplist_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UI / f) for f in ('SettingsSections.java', 'DeviceScreens.java', 'SettingsHelp.java',
                        'SettingsSearch.java', 'ArabicText.java', 'GameAreas.java', 'HelpList.java')] + [str(APP / 'jvmtest/java/dev/peanuts/ui/HelpListJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.HelpListJvmTest', str(ASSETS / 'help_words.tsv'), str(ASSETS / 'i18n'), langs], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Source(unittest.TestCase):
    def test_list(self):
        self.assertEqual(len(ENTRIES), LIST.count('\n            e("'))
        self.assertGreaterEqual(len(ENTRIES), 60)
        for m in ENTRIES:
            q, a = m[4], m[5]
            self.assertTrue(q.endswith('?'), q)
            self.assertLessEqual(len(re.findall(r'[.?](?: |$)', a)), 5, f'{m[0]}: short answers')
            self.assertLessEqual(len(a), 260, m[0])
            for bad in (r'https?:|www\.', r'(?i)xbox|ps2|playstation|saturn', r'(?i)torrent|\broms?\b', r'!|—|–'):
                self.assertNotRegex(q + a, bad, m[0])

    def test_rows_are_made(self):
        """A row an answer opens is made by the app, not only named in the tables"""
        tables = {'SettingsSections.java', 'SettingsHelp.java', 'GameAreas.java', 'GameHelp.java', 'HelpList.java', 'HelpAsk.java'}
        code = '\n'.join(p.read_text(encoding='utf-8') for p in JAVA.rglob('*.java') if p.name not in tables)
        for m in ENTRIES:
            if m[3]:
                self.assertIn(f'"{m[3]}"', code, f'{m[0]}: no row "{m[3]}" is made')

    def test_nothing_sent_or_kept(self):
        for src in (LIST, ASK):
            self.assertNotRegex(src, r'java\.net|HttpURL|openConnection|SharedPreferences|Prefs\.|FileOutputStream|putString|Ctl\.')
            for log in re.findall(r'Log\.\w\(.*', src):
                self.assertNotIn('query', log)
        self.assertNotIn('System.out', LIST)

    def test_words(self):
        rows = [r.split('\t') for r in (ASSETS / 'help_words.tsv').read_text(encoding='utf-8').splitlines() if not r.startswith('#')]
        self.assertEqual([r[0] for r in rows], [m[0] for m in ENTRIES], 'one line for each entry, in the list\'s order')
        for r in rows:
            self.assertEqual(len(r), 2, r)
            self.assertNotRegex(r[1], r'https?:|\.(com|net|org)\b')

    def test_wired(self):
        main = (JAVA / 'nxnative/android/MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('"Help chat", v -> dev.peanuts.ui.HelpAsk.open(this, helpWays())', main)
        self.assertIn('AllGamesActivity.reportPick(this)', main.split('helpWays() {')[1][:500])
        for f in ('SettingsPage.java', 'GamePage.java'):
            self.assertIn('HelpAsk.answers(a, query, null)', (UI / f).read_text(encoding='utf-8'), f)
        self.assertIn("I don't know the answer to that.", ASK)
        self.assertIn('title.setMaxLines(4);', (UI / 'SearchSheet.java').read_text(encoding='utf-8'), 'a question shows whole, not cut at one line')


if __name__ == '__main__':
    unittest.main()
