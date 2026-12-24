"""Landscape without Android's bars: the launcher's pages hide the status and navigation bars in landscape, as a game does, and keep them in portrait.

dev.peanuts.ui.SystemBars does it in one place. NxApp.onCreate installs it in every process but the game's, and it then fits every activity's window
once the activity has made its content. It fits the window again when the window gets the focus back and when its size changes (a turn, a fold, a
resize). Play together's pages are whole windows of their own (LocalPage), and they hand their window to it too. A swipe from the edge shows the bars
for a moment (BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE, as GameActivity.immersive). The tests read the sources and the manifest."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src/main/java'
BARS = SRC / 'dev/peanuts/ui/SystemBars.java'
MANIFEST = REPO / 'android/app/src/main/AndroidManifest.xml'
# The game's windows hide the bars in every orientation themselves: the game, its companion on the built-in display, the companion's page over the game
# and Arrange screens. The black cover of Screens off hides them with its own flags
OWN = {'dev/nxnative/android/GameActivity.java', 'dev/peanuts/CompanionScreen.java', 'dev/peanuts/CompanionDialog.java',
       'dev/peanuts/ArrangeScreens.java', 'dev/peanuts/ui/SystemBars.java',
       'dev/nxnative/android/Compat.java'}   # 3DECKER-NX: Compat.hideBars/showBars, the bars on every Android (its own flags before 11); SystemBars and the game call it


def read(p):
    return p.read_text(encoding='utf-8')


def java_files():
    return {p.relative_to(SRC).as_posix(): read(p) for p in SRC.rglob('*.java')}


class Helper(unittest.TestCase):
    def setUp(self):
        self.src = read(BARS)

    def test_installed_in_every_process_but_the_games(self):
        app = read(SRC / 'dev/nxnative/android/NxApp.java')
        self.assertIn('dev.peanuts.ui.SystemBars.install(this);', app)
        install = self.src[self.src.index('public static void install('):self.src.index('public static void watch(')]
        self.assertIn('p.endsWith(":game")) return;', install)
        self.assertIn('onActivityPostCreated(Activity a, Bundle b) { watch(a.getWindow(), gameScreen(a.getClass().getName())); }', install, 'after setContentView, every activity')

    def test_fitted_again_on_focus_and_resize(self):
        watch = self.src[self.src.index('public static void watch('):self.src.index('static void fit(')]
        self.assertIn('addOnWindowFocusChangeListener(focus -> { if (focus) fit(w, game); })', watch)
        self.assertIn('addOnLayoutChangeListener(', watch)
        self.assertIn('if (r - l != or - ol || b - t != ob - ot) fit(w, game);', watch, 'only a new size fits again: hiding the bars never loops')

    def test_landscape_hides_portrait_shows(self):
        fit = self.src[self.src.index('static void fit('):]
        # 3DECKER-NX: through Compat (Android 10-11 have no insets controller): landscape hides with the swipe behaviour, portrait shows
        self.assertRegex(fit, r'orientation == Configuration\.ORIENTATION_LANDSCAPE\) dev\.nxnative\.android\.Compat\.hideBars\(w\);\s*else dev\.nxnative\.android\.Compat\.showBars\(w\);')
        compat = read(SRC / 'dev/nxnative/android/Compat.java')
        self.assertIn('c.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); c.hide(WindowInsets.Type.systemBars());', compat)
        self.assertIn('if (c != null) c.show(WindowInsets.Type.systemBars());', compat)
        game = read(SRC / 'dev/nxnative/android/GameActivity.java')
        self.assertIn('Compat.hideBars(getWindow());', game, 'the same swipe as the game')


class OtherConsoles(unittest.TestCase):
    def test_game_screens_keep_the_bars_hidden(self):
        """3DECKER-NX: a game of another console is not in the :game process: held upright, its screen hides the bars too (they covered the touch controls)"""
        src = read(BARS)
        self.assertIn('if (game || w.getContext()', src[src.index('static void fit('):])
        screens = src[src.index('static boolean gameScreen('):src.index('public static void install(')]
        named = re.findall(r'"([\w.]+)"', screens)
        play = read(SRC / 'dev/nxnative/android/AllGamesPlay.java')
        used = re.findall(r'"([\w.]+)"', play[play.index('String[] SCREENS = {'):play.index('};', play.index('String[] SCREENS = {'))])
        for f in ('Gba', 'N64'):
            used += re.findall(r'String SCREEN = "([\w.]+)"', read(SRC / f'dev/nxnative/android/{f}.java'))
        self.assertEqual(len(used), 5)
        for u in used + ['dev.nxnative.android.s2.GameActivity']:
            self.assertTrue(any(u == n or n.startswith('.') and u.endswith(n) for n in named), u)


class EveryWindow(unittest.TestCase):
    def test_every_activity_is_covered(self):
        """Each activity is in a process SystemBars is installed in, or in the game's process, where it hides the bars itself"""
        for m in re.finditer(r'<activity\s(.*?)/?>', read(MANIFEST), re.S):
            attrs = m.group(1)
            name = re.search(r'android:name="([^"]+)"', attrs).group(1)
            proc = re.search(r'android:process="([^"]+)"', attrs)
            if proc and proc.group(1).endswith(':game'):
                cls = name if '.' in name.lstrip('.') else 'dev.nxnative.android' + name
                path = cls.replace('.', '/') + '.java'
                self.assertIn(path, OWN, name + ' runs in the game process: it must hide the bars itself')

    def test_one_place(self):
        """No launcher page hides or shows the bars on its own: SystemBars decides for all of them"""
        bars = re.compile(r'\.(hide|show)\((android\.view\.)?WindowInsets\.Type\.(systemBars|statusBars|navigationBars)\(\)')
        for path, src in java_files().items():
            if bars.search(src):
                self.assertIn(path, OWN, path + ' hides or shows the system bars itself; let dev.peanuts.ui.SystemBars do it')

    def test_whole_window_dialogs_are_watched(self):
        """A dialog in the launcher's theme fills the window: it hands its window to SystemBars, else the bars come back over it"""
        for path, src in java_files().items():
            if re.search(r'new (android\.app\.)?Dialog\([^;]*R\.style\.Theme_Banana\)', src):
                self.assertIn('SystemBars.watch(', src, path)
        self.assertIn('dev.peanuts.ui.SystemBars.watch(w);', read(SRC / 'dev/peanuts/local/LocalPage.java'))


if __name__ == '__main__':
    unittest.main()
