"""One search over every setting (dev.peanuts.ui.SettingsSearch, SettingsPage's search sheet, AdvancedPort): the matching and order on the JVM
(android/app/src/jvmtest's SettingsSearchJvmTest; skipped without a JDK), and the wiring: Advanced's own search is reached by the names upstream's
source has, a search sheet opens from each section's page, a row found jumps to its place."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
UI = APP / 'main/java/dev/peanuts/ui'
UP = APP / 'main/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='settingssearch_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UI / f) for f in ('SettingsSections.java', 'DeviceScreens.java', 'SettingsHelp.java', 'SettingsSearch.java', 'ArabicText.java')]
                           + [str(APP / 'jvmtest/java/dev/peanuts/ui/SettingsSearchJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.SettingsSearchJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_game_rows_jvm(self):
        with tempfile.TemporaryDirectory(prefix='gamerowsearch_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UI / f) for f in ('SettingsSections.java', 'DeviceScreens.java', 'SettingsHelp.java', 'SettingsSearch.java', 'ArabicText.java',
                            'GameAreas.java', 'GameHelp.java', 'GameRowSearch.java')] + [str(APP / 'jvmtest/java/dev/peanuts/ui/GameRowSearchJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.GameRowSearchJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Advanced(unittest.TestCase):
    """AdvancedPort calls these directly: upstream's Advanced search and the page that opens with it"""

    def test_names_exist(self):
        port = (UI / 'AdvancedPort.java').read_text(encoding='utf-8')
        settings = (UP / 'AdvancedSettings.java').read_text(encoding='utf-8')
        table = (UP / 'AdvancedTable.java').read_text(encoding='utf-8')
        main = (UP / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('AdvancedTable.visible(AdvancedSettings.table(c), titleId, false, query)', port)
        self.assertRegex(settings, r'public static synchronized List<AdvancedTable\.Row> table\(Context c\)')
        self.assertRegex(table, r'public static List<Row> visible\(List<Row> rows, String titleId, boolean dev, String query\)')
        self.assertIn('new Hit(String.valueOf(r.title()), String.valueOf(r.tryIf))', port)
        self.assertRegex(table, r'public static final class Row \{')
        self.assertRegex(table, r'public String name = "", [^;]*\btryIf = ""')
        self.assertRegex(table, r'public String title\(\) \{')
        self.assertIn('((MainActivity) a).openAdvanced(titleId, name);', port)
        self.assertRegex(main, r'public void openAdvanced\(String titleId, String name\)')
        self.assertIn('EditText q = new EditText(a);', (UP / 'AdvancedPage.java').read_text(encoding='utf-8'), 'the Advanced page has its search field')


class Wiring(unittest.TestCase):
    def test_home_find(self):
        self.assertIn('boolean shown = find.isEmpty() || SettingsSearch.finds(r.name(), find);', (UI / 'Library.java').read_text(encoding='utf-8'))

    def test_sheet_and_jump(self):
        page = (UI / 'SettingsPage.java').read_text(encoding='utf-8')
        self.assertIn('iconButton(a, "search", R.drawable.ic_search, "Search settings", v -> openSearch(a))', page)
        self.assertIn('SettingsSearch.find(titles, texts, query)', page)
        self.assertIn('AdvancedPort.hits(a, query, null, null)', page)
        self.assertIn('() -> jump(row)', page)
        self.assertIn('PUi.add(col, searchField(a), 8);', page, 'the overview has the search as a field across it')
        port = (UI / 'AdvancedPort.java').read_text(encoding='utf-8')
        self.assertIn('() -> open(a, query, titleId, name)', port, 'one of Advanced opens it with the words typed')
        sheet = (UI / 'SearchSheet.java').read_text(encoding='utf-8')
        self.assertIn('v -> { d.dismiss(); h.go.run(); }', sheet)
        self.assertIn('if (k != KeyEvent.KEYCODE_BUTTON_B) return false;', sheet)

    def test_game_page(self):
        """A game's page has the same sheet: a magnifier beside Back (wide, a phone) and in an area's header, its rows from every area, its Advanced"""
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('iconButton(a, "search", R.drawable.ic_search, "Search this game\'s settings", v -> openSearch(a))', page)
        self.assertEqual(page.count('searchButton(a)'), 3, 'the panel, a phone\'s top, a phone\'s area')
        self.assertIn('SearchSheet.open(a, ', page)
        self.assertIn('AdvancedPort.hits(a, query, f.titleId, f.name)', page)
        self.assertIn('GameRowSearch.offered(r.getVisibility() == View.VISIBLE', page, 'hidden or unavailable rows stay out')
        self.assertIn('if (want != null) p.post(() -> { if (pane == p) reveal(want); });', page, 'the row found shows once its area is laid')
        port = (UP / 'GamePagePort.java').read_text(encoding='utf-8')
        self.assertIn('a.gameTab(c, g, saves);', port, "Saves', Files' and Help's rows are found from any area")

    def test_ui_rules(self):
        for f in ('SettingsSearch.java', 'GameRowSearch.java', 'SearchSheet.java', 'AdvancedPort.java', 'SettingsPage.java'):
            src = (UI / f).read_text(encoding='utf-8')
            strings = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', src))
            for bad in ('·', '•', ' - ', '–', '—', '!'):
                self.assertNotIn(bad, strings, f'{f}: {bad!r} in its text')


if __name__ == '__main__':
    unittest.main()
