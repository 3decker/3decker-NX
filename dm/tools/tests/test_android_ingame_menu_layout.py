"""3DECKER-NX: the in-game menus share one layout (dev.peanuts.ingame.MenuSpec). The Switch 2 side is its own module and has its own copy of the numbers
(s2/.../MenuSpec.java): the two must say the same. Also checks the entries' order (Pause, the sections, Send a report, Stop), the Stop question's words in
every menu and the emulators' entry name."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src/main/java'
S2 = REPO / 's2/android/app/src/main'
APP_SPEC = APP / 'dev/peanuts/ingame/MenuSpec.java'
S2_SPEC = S2 / 'java/dev/nxnative/android/MenuSpec.java'


def read(p):
    return p.read_text(encoding='utf-8')


def constants(src):
    """NAME -> value text of every static final field (each name of a comma list), blanks dropped"""
    out = {}
    for m in re.finditer(r'static final (?:int|float|String)(?:\[\])? ([^;]+);', src):
        for part in re.split(r',\s*(?=[A-Z_]+\s*=)', m.group(1)):
            name, _, value = part.partition('=')
            out[name.strip()] = re.sub(r'\s+', '', value)
    return out


def xml_string(name):
    m = re.search(r'<string name="%s">([^<]*)</string>' % name, read(S2 / 'res/values/strings.xml'))
    return m.group(1) if m else None


class InGameMenuLayout(unittest.TestCase):
    def test_mark_row(self):
        """Mark this moment sits with the reports, writes Feedback's mark line and says its number"""
        menu = read(APP / 'dev/nxnative/android/InGamePanel.java')
        attach = menu[menu.index('static void attach('):menu.index('menu.items(rows, stop);')]
        at = [attach.index(s) for s in ('"Controllers"', '"Mark this moment"', '"Share log"', '"Send a report"')]
        self.assertEqual(at, sorted(at))
        self.assertIn('Native.note(Feedback.markLine(++marks', menu)
        self.assertIn('"Mark {}"', menu)

    def test_same_numbers_and_icons(self):
        app, s2 = constants(read(APP_SPEC)), constants(read(S2_SPEC))
        for name in ['ROW_MIN_DP', 'ROW_DP', 'ICON_DP', 'ICON_GAP_DP', 'ROW_SP', 'TITLE_SP', 'DETAIL_SP', 'ICON_PAUSE', 'ICON_RESUME', 'ICON_PERFORMANCE',
                     'ICON_DISPLAY', 'ICON_CONTROLS', 'ICON_GENERAL', 'ICON_REPORT', 'ICON_STOP']:
            self.assertIn(name, app, name)
            self.assertEqual(app[name], s2.get(name), name)
        self.assertEqual(app['ROW_MIN_DP'], '48')
        self.assertTrue(all(int(v) >= 48 for v in app['ROW_DP'].strip('{}').split(',')))

    def test_icons_exist(self):
        res = REPO / 'android/app/src/peanuts/res/drawable'
        for name, value in constants(read(APP_SPEC)).items():
            if name.startswith('ICON_') and value.startswith('"'):
                self.assertTrue((res / ('pis_' + value.strip('"').replace('-', '_') + '.xml')).is_file(), value)

    def test_stop_words(self):
        words = dict(re.findall(r'\b(STOP_[A-Z]+) = "([^"]*)"', read(APP_SPEC)))   # as written (the message has blanks and a ;)
        self.assertEqual(sorted(words), ['STOP_CONFIRM', 'STOP_KEEP', 'STOP_MESSAGE', 'STOP_TITLE'])
        self.assertEqual(xml_string('game_stop_the_game_2'), words['STOP_TITLE'])
        self.assertEqual(xml_string('game_the_game_ends_unsaved_progress'), words['STOP_MESSAGE'])
        self.assertEqual(xml_string('game_keep_running'), words['STOP_KEEP'])
        self.assertEqual(xml_string('common_stop'), words['STOP_CONFIRM'])
        # the quick menu's General › Stop the game
        quick = read(APP / 'dev/nxnative/android/SidePanel.java')
        self.assertIn('setTitle("%s").setMessage("%s")' % (words['STOP_TITLE'], words['STOP_MESSAGE']), quick)
        self.assertIn('setNegativeButton("%s"' % words['STOP_KEEP'], quick)
        for f in ('GameMenu.java', 'GameRows.java'):
            src = read(APP / 'dev/peanuts/ingame' / f)
            for k in words:
                self.assertIn('MenuSpec.' + k, src, f + ' ' + k)
            self.assertNotIn('"Keep playing"', src, f)

    def test_order(self):
        drawer = read(S2 / 'java/dev/nxnative/android/SidePanel.java')
        build = drawer[drawer.index('private void buildMenu()'):]
        build = build[:build.index('paintMenu();')]
        at = [build.index(s) for s in ('MenuSpec.ICON_PAUSE', 'MenuSpec.TAB_ICONS[i]', 'MenuSpec.ICON_REPORT', 'MenuSpec.ICON_STOP')]
        self.assertEqual(at, sorted(at))
        self.assertIn('{"Performance", "Display", "Controls", "General"}', drawer)
        menu = read(APP / 'dev/nxnative/android/InGamePanel.java')
        attach = menu[menu.index('static void attach('):menu.index('menu.items(rows, stop);')]
        at = [attach.index(s) for s in ('"Pause the game"', '"Quick menu"', '"Controllers"', '"Send a report"', '"Stop the game"')]
        self.assertEqual(at, sorted(at))
        # the Switch 1 rows' icons are MenuSpec's (written out there: peanuts/tests/test_ingame_menus.py reads the rows as literals)
        spec = constants(read(APP_SPEC))
        for icon, title in (('ICON_PAUSE', 'Pause the game'), ('ICON_CONTROLS', 'Controllers'), ('ICON_REPORT', 'Send a report'), ('ICON_STOP', 'Stop the game')):
            self.assertIn('new GameMenu.Item(%s, "%s"' % (spec[icon], title), attach, title)

    def test_emulator_entry(self):
        self.assertIn('Lang.pick(a, "Send a report", "Enviar reporte"', read(APP / 'dev/nxnative/android/EmuMenus.java'))
        self.assertIn('+            label = tr("Send a report"),', read(REPO / 'android/wiiulib/cemu-0.5-3decker.patch'))
        for lang in ('es', 'pt'):
            self.assertIn('msgid "Send a report"', read(REPO / 'android/wiiulib/assets/translations' / lang / 'cemu.po'))


if __name__ == '__main__':
    unittest.main()
