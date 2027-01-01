"""A game's page in areas (dev.peanuts.ui.GamePage, GameAreas; dev.nxnative.android.GamePagePort): the areas' table and Y's presses (Presses,
#599) on the JVM (android/app/src/jvmtest's GameAreasJvmTest and PressesJvmTest; skipped without a JDK), and the wiring: the marked hooks in
GameSettings, the port's harvest of upstream's tabs, Mods & Cheats as an area (CheatsPage.area), Back and Home, and a drawable for every icon the
table names."""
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
DRAWABLE = APP / 'peanuts/res/drawable'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='gameareas_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'GameAreas.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/ui/GameAreasJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.GameAreasJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_help_jvm(self):
        with tempfile.TemporaryDirectory(prefix='gamehelp_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'GameAreas.java'), str(UI / 'GameHelp.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/ui/GameHelpJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.GameHelpJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_presses_jvm(self):
        # issue #599: the release of the Y press that opened the page (Library's cover) does not play; a press on the page does
        with tempfile.TemporaryDirectory(prefix='presses_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'Presses.java'),
                            str(APP / 'jvmtest/java/dev/peanuts/ui/PressesJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.PressesJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wiring(unittest.TestCase):
    def test_hooks_in_game_settings(self):
        gs = (UP / 'GameSettings.java').read_text(encoding='utf-8')
        build = gs[gs.index('static void build(MainActivity a, LinearLayout content, Game g'):]
        first = build.split('\n')[1]
        self.assertIn('if (GamePagePort.build(a, content, g, again, close)) return;', first, 'the page in areas is build\'s first line')
        self.assertIn('// PEANUTS', first)
        self.assertRegex(gs, r'boolean wide = .*>= 600 && !GamePagePort\.harvesting\(\);\s+// PEANUTS')
        self.assertIn('{ Boolean s = GamePagePort.step(g, delta); if (s != null) return s; }   // PEANUTS', gs)
        self.assertIn('GamePagePort.at(t);', gs, 'Settings › Users opens the page at Saves')

    def test_port_harvests_upstreams_tabs(self):
        port = (UP / 'GamePagePort.java').read_text(encoding='utf-8')
        self.assertIn('if (harvesting || !dev.peanuts.ui.GamePage.used(a)) return false;', port)
        self.assertIn('harvesting = true;', port)
        self.assertRegex(port, r'finally \{\s+harvesting = false;\s+tab\(was\);', 'upstream\'s tab is put back, whatever happens')
        self.assertIn('off(a, g, GameSettings.PERFORMANCE, again, close)', port)
        self.assertNotIn('GameSettings.GAME, again', port, 'one build of the page has every section: no second one')
        gs = (UP / 'GameSettings.java').read_text(encoding='utf-8')
        self.assertIn('Section[] all = GamePagePort.harvesting() ? new Section[] {picture, speed, options, controls, advanced} : perf ?', gs)
        self.assertIn('a.gameTab(f.saves, g, true)', port)
        self.assertIn('a.gameTab(f.storage, g, false)', port)

    def test_mods_and_cheats_is_an_area(self):
        cp = (APP / 'main/java/dev/peanuts/mods/CheatsPage.java').read_text(encoding='utf-8')
        self.assertIn('public static void area(Activity a, LinearLayout pane', cp)
        for at in ('public static boolean build(', 'public static boolean onBack(', 'public static boolean stepTab('):
            i = cp.index(at)
            self.assertIn('if (inArea) return false;', cp[i:i + 400], f'{at} stands aside in the area')
        self.assertIn('if (own) stick(content, top);', cp, 'no top that stays in the area')
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('dev.peanuts.mods.CheatsPage.area(a, body, f.titleId, f.name, f.gameDir, f.packDir, f.again);', page)

    def test_back_and_home(self):
        sp = (UI / 'SettingsPage.java').read_text(encoding='utf-8')
        self.assertIn('if (GamePage.onBack(a)) return true;', sp)
        self.assertIn('GamePage.left();', sp)
        bs = (UI / 'BottomScreen.java').read_text(encoding='utf-8')
        self.assertIn('GamePage.left();', bs)

    def test_y_plays_but_not_in_mods_and_cheats(self):
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('e.getKeyCode() != KeyEvent.KEYCODE_BUTTON_Y || GameAreas.MODS.equals(area)', page)
        self.assertIn('if (playPress.released(e.getKeyCode(), e.getAction(), e.getRepeatCount(), e.getDownTime(), e.getFlags())) play.performClick();', page,
                      'Y plays at the release of a press the page saw (#599)')
        self.assertNotIn('ACTION_UP', page[page.index('private static boolean playKey('):page.index('private static View paneTarget()')],
                         'no release without its press plays')
        lib = (UI / 'Library.java').read_text(encoding='utf-8')
        self.assertIn('if (ev.getAction() == KeyEvent.ACTION_DOWN && ev.getRepeatCount() == 0 && code == KeyEvent.KEYCODE_BUTTON_Y) {', lib,
                      "the cover's Y acts at the press, which the page never sees: PressesJvmTest plays that order")
        ys = [l.strip() for l in page.splitlines() if '"Y"' in l]
        self.assertTrue(all('PLAY = {"Y", "Play"}' in l or 'new String[] {"Y", playLabel}' in l for l in ys),
                        f'Y only in the keys of the second screen (Play, or the Build area button), no Y glyph on the button: {ys}')

    def test_presses_constants_match_android(self):
        # KeyEvent.ACTION_DOWN / ACTION_UP / FLAG_CANCELED, and the key codes PressesJvmTest uses (KEYCODE_BUTTON_Y / _A / _L1)
        self.assertIn('ACTION_DOWN = 0, ACTION_UP = 1, FLAG_CANCELED = 0x20', (UI / 'Presses.java').read_text(encoding='utf-8'))
        self.assertIn('Y = 100, A = 96, L1 = 102', (APP / 'jvmtest/java/dev/peanuts/ui/PressesJvmTest.java').read_text(encoding='utf-8'))

    def test_every_icon_has_a_drawable(self):
        src = (UI / 'GameAreas.java').read_text(encoding='utf-8')
        table = src[src.index('static {'):src.index('/** The headings upstream builds')]
        icons = {i for _, i in re.findall(r'"([A-Z0-9][^"]*)", "([a-z][a-z0-9-]*)"', table)}   # group(...): title, icon
        icons |= set(re.findall(r'new Area\([A-Z]+, "[^"]+", "([a-z-]+)"', src))
        icons |= {v for v in re.findall(r'OPTION_EMOJI\.put\("[^"]+", "([a-z-]+)"\)', src)}
        icons |= {i for row in re.findall(r'\{"[A-Z][^}]*\}', src[src.index('BY_VALUE = {'):]) for i in re.findall(r'"([a-z][a-z-]+)"', row)}
        icons |= {'game', 'update', 'dlc', 'warning'}   # Game files' rows (GamePage.filesIcons)
        self.assertGreater(len(icons), 50)
        missing = sorted(i for i in icons if not (DRAWABLE / f'pi_{i.replace("-", "_")}.xml').is_file())
        self.assertEqual([], missing, 'every icon the page names is a drawable of the app')

    def test_no_row_of_ours_is_left_under_more(self):
        # 3DECKER-NX: every row GameSettings builds in Picture, Speed and Controls has its place in the table: under More nobody finds it
        src = (UI / 'GameAreas.java').read_text(encoding='utf-8')
        known = {t for t, _ in re.findall(r'"([A-Z0-9][^"]*)", "([a-z][a-z0-9-]*)"', src[src.index('static {'):src.index('/** The headings upstream builds')])}
        gs = (UP / 'GameSettings.java').read_text(encoding='utf-8')
        gs = gs[gs.index('// ---- Picture ----'):gs.index('// ---- Game options: the profile')] + gs[gs.index('// ---- Controls ----'):gs.index('// ---- Advanced: for testers')]
        titles = set(re.findall(r'new Ui\.Setting\(a, "[^"]+", "([^"]+)"', gs))
        for f in ('ScreenMode', 'ResScale', 'PictureFx', 'BatterySaver', 'HeatMode', 'TiltButtons'):
            self.assertIn(f + '.', gs)
            java = (UP / f'{f}.java').read_text(encoding='utf-8')
            for m in re.finditer(r'static Ui\.Setting (?:row|texRow|tryRow)\(.*?\n    \}', java, re.S):
                titles |= set(re.findall(r'new Ui\.Setting\(a, "[^"]+", "([^"]+)"', m.group(0)))
        self.assertGreater(len(titles), 20)
        self.assertEqual([], sorted(titles - known))

    def test_graphics_shows_every_group(self):
        # 3DECKER-NX: each group is drawn once: Most used on the page, every other behind More options or in the two columns; a row no table knows too (More)
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        g = page[page.index('private static void graphics(Activity a'):page.index('private static LinearLayout column(')]
        self.assertEqual(2, g.count('for (String g : GameAreas.groups(GameAreas.GRAPHICS)) {'))
        self.assertIn('if (g.equals(GameAreas.MOST_USED)) { group(', g)
        self.assertIn('if (rows == null || rows.isEmpty() || g.equals(GameAreas.MOST_USED)) continue;', g)
        self.assertEqual(2, g.count('group(a, '))
        self.assertIn('moreOpen = rowOf(box, title) != null;', page, 'a row the search finds under More options opens it')
        main = (UP / 'MainActivity.java').read_text(encoding='utf-8')
        size = main[main.index('public void onConfigurationChanged('):]
        self.assertIn('build();', size[:size.index('\n    }')], 'folding or unfolding the phone draws the page again')
        self.assertIn('columns(a)', g, 'for the window as it is at that moment')

    def test_a_short_line_hides_no_warning(self):
        # the short line takes the place of the usual long ones only, and those are said in the row's own sheet
        words = (UP / 'SettingWords.java').read_text(encoding='utf-8')
        brief = re.findall(r'BRIEF\.put\("([^"]+)"', words)
        self.assertEqual(13, len(set(brief)))
        ui = (UP / 'Ui.java').read_text(encoding='utf-8')
        self.assertIn('boolean own = now.length() > 0 && !now.equals(plain) && !usual.contains(now);', ui)
        gs = (UP / 'GameSettings.java').read_text(encoding='utf-8')
        self.assertIn('Arrays.asList(ResScale.NOTE, ScreenMode.NOTE, PictureFx.NOTE, PictureFx.TEX_NOTE, BatterySaver.NOTE, HeatMode.NOTE)', gs)
        for f, said in (('ResScale', '.setMessage(own(a, id, NOTE))'), ('ScreenMode', '.setMessage(said(a, id))'), ('PictureFx', '.setMessage(Pack.guestVulkan(id) ? GUEST : TEX_NOTE)'),
                        ('BatterySaver', '.setMessage(NOTE)'), ('HeatMode', '.setMessage(note(a, id))')):
            self.assertIn(said, (UP / f'{f}.java').read_text(encoding='utf-8'))

    def test_a_phone_gets_the_areas_too(self):
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('public static boolean used(Context c) { return true; }', page)
        self.assertIn('if (!wide) phoneTop(a, p, f);', page, 'a phone: the game at the top of the tiles')
        self.assertIn('if (!wide) h.addView(PUi.back(a, v -> backKey(a)));', page, 'a phone: an area is a page of its own, with Back')
        self.assertIn('boolean upright = !wide;', page, 'a phone: upright tiles in two columns')

    def test_the_second_screen_explains_the_page(self):
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('if (now != null) explain(now);', page, 'what the focus is on is explained')
        for f in ('private static void explainGame()', 'private static void explainArea(String key)', 'private static void explainPlay()',
                  'private static void explainRow(View row, String title, String areaKey)'):
            self.assertIn(f, page)
        self.assertIn('e.flip = () -> { if (sw.isEnabled()) { sw.toggle(); explainRow(row, title, areaKey); } };', page, 'a switch flips from the second screen')
        self.assertIn('if (v.getOnFocusChangeListener() != null) return true;', page, "Mods & Cheats' rows explain themselves")
        screen = (UI / 'BottomScreen.java').read_text(encoding='utf-8')
        self.assertIn('public java.util.List<String[]> keys;', screen)
        panel = (UI / 'BottomPanel.java').read_text(encoding='utf-8')
        self.assertIn('boolean show = pad && e != null && e.keys != null && !e.keys.isEmpty();', panel, 'the keys only while a controller is connected')
        self.assertIn('if (page == EXPLAIN) bindKeys(shownExplain);', panel, 'a controller that comes or goes shows or hides them')
        self.assertIn('exCard.animate().cancel();', panel, 'a fade still running does not take the card back to nothing')

    def test_the_shader_update_is_one_line(self):
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertNotIn('detach(got.shader)', page, 'no card of text over the tiles')
        self.assertIn('PUi.add(side, shaderLine(a, got.shader), 12);', page, "wide: one line in the game's panel, under the play time")
        self.assertIn('PUi.add(p, shaderLine(a, got.shader), 10);', page, 'a phone: one line under Play')
        self.assertIn('update.performClick()', page, "the sheet's Update shaders is the card's own button (upstream's action)")
        self.assertIn('if (now == shaderView) { explainShader(); return true; }', page, "the second screen has the card's words")

    def test_whats_new_is_one_line(self):
        page = (UI / 'GamePage.java').read_text(encoding='utf-8')
        self.assertIn('PUi.add(side, whatsNew, 10);', page, "wide: one line in the game's panel, under the facts")
        self.assertIn('PUi.add(p, whatsNew, 12);', page, 'a phone: one line between the facts and Play')
        self.assertIn('KitsUi.history(a, f.titleId, f.name, inUse(f))', page, "A or a tap: every version, in the Build area's sheet")
        self.assertIn('if (now == newsView) { explainNews(); return true; }', page, 'the second screen has the three newest')
        self.assertIn('if (!f.titleId.equals(newsFor)) { newsFor = f.titleId; news = dev.peanuts.build.Kits.history(a, f.titleId); newsKit = dev.peanuts.build.Kits.version(a, f.titleId); }', page,
                      "the history and the kit's version are read once a game, not at every area")
        self.assertIn('dev.peanuts.build.KitNotes.Version v = dev.peanuts.build.KitNotes.news(news, inUse(f), newsKit);\n        if (v == null) return null;', page,
                      'only while the build is older than the newest kit: not built, built with it, or no history, no line (KitsJvmTest proves the rule)')

    def test_no_separator_glyphs_in_the_pages_words(self):
        for f in ('GamePage.java', 'GameAreas.java', 'GameHelp.java'):
            src = (UI / f).read_text(encoding='utf-8')
            for s in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', src):
                self.assertNotIn('·', s, f'{f}: {s}')
                self.assertNotIn('—', s, f'{f}: {s}')


if __name__ == '__main__':
    unittest.main()
