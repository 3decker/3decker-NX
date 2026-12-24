"""Settings › Help › I come from Peanuts (dev.nxnative.android.FromPeanuts) and A game fails or runs slow (AllGamesActivity.reportPick): the places the guide
names are where the app has them, in each language, and its texts keep the project's style."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAIN = REPO / 'android/app/src/main'
UP, UI = MAIN / 'java/dev/nxnative/android', MAIN / 'java/dev/peanuts/ui'


def read(p):
    return Path(p).read_text(encoding='utf-8')


def table(lang):
    return dict(line.split('\t', 1) for line in read(MAIN / f'assets/3decker-nx/i18n/{lang}.tsv').splitlines() if '\t' in line and not line.startswith('#'))


def steps():
    src = read(UP / 'FromPeanuts.java')
    body = src[src.index('STEPS = {'):src.index('static void show(')]
    words = [w for w in re.findall(r'"((?:[^"\\]|\\.)*)"', body)]
    assert len(words) % 3 == 0, 'each text in en, es and pt'
    return [words[i:i + 3] for i in range(0, len(words), 3)]


class Guide(unittest.TestCase):
    def test_the_places_it_names(self):
        texts = steps()
        areas = read(UI / 'GameAreas.java')
        self.assertIn('group(FILES, "Pack", "Export pack…", "pack-out", "Import pack…", "pack-in");', areas)
        self.assertIn('new Area(FILES, "Files"', areas)
        self.assertRegex(areas, r'group\(SAVES, "Saves", "Back up saves"[^;]*"Import save"')
        self.assertIn('"Import pack…"', read(UI / 'GameSheet.java').split('void filesArea(')[1], 'before the first Prepare too')
        pack, save = next(t for t in texts if 'Export pack…' in t[0]), next(t for t in texts if 'Back up saves' in t[0])
        self.assertIn('Files › Import pack…', pack[0])
        self.assertIn('Saves › Import save', save[0])
        for i, lang in ((1, 'es'), (2, 'pt')):
            m = table(lang)
            self.assertIn(f"{m['Files']} › {m['Import pack…']}", pack[i])
            self.assertIn(f"{m['Saves']} › {m['Import save']}", save[i])
            self.assertIn(m['Add folder'], texts[1][i], 'the button under the guide')
            self.assertIn('Files › Export pack…', pack[i], "Peanuts' own words: it is in English")
            self.assertIn('Saves › Back up saves', save[i])

    def test_style(self):
        for t in steps():
            for w in t:
                for bad in ('—', '–', ' - ', '!', '·'):
                    self.assertNotIn(bad, w)


class Report(unittest.TestCase):
    def test_the_picked_game_goes_to_the_report_there_is(self):
        main, page = read(UP / 'MainActivity.java'), read(UP / 'AllGamesActivity.java')
        answer = main[main.index('if (request == AllGamesActivity.REPORT_PICK) {'):]
        self.assertLess(answer.index('ReportIssue.pick(this, g);'), answer.index('FeedbackFlow.build(this, id,'))
        self.assertIn('if (reporting()) { report(it); return; }', page)
        self.assertIn('FeedbackFlow.otherConsole(', page[page.index('private void report(Item it)'):])
        codes = re.findall(r'(?:PICK|REQUEST|REQ|REPORT_PICK)\w* = (73\d\d)', page + read(UP / 'OtherEmuReport.java') + read(UP / 'Compat.java'))
        self.assertEqual(len(codes), len(set(codes)), 'request codes')


if __name__ == '__main__':
    unittest.main()
