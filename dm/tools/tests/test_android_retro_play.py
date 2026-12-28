"""Save states, the automatic state and fast forward of every console on LibretroDroid (RetroState, RetroSpeed, RetroPlay): the files and the rules on the JVM (skipped
without a JDK), both game screens on the same code, and the texts in Spanish and Portuguese."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
PKG = 'java/dev/nxnative/android'
SCREENS = ('gba/' + PKG + '/GbaActivity.java', 'n64/' + PKG + '/N64Activity.java')


def read(rel):
    return (SRC / rel).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory(prefix='retrostate_') as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            srcs = [SRC / 'main' / PKG / f for f in ('RetroState.java', 'RetroSpeed.java', 'RetroSave.java')] + [SRC / 'jvmtest' / PKG / 'RetroStateJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(out)] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.RetroStateJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


    def test_held_buttons(self):
        with tempfile.TemporaryDirectory(prefix='retrokeys_') as t:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(SRC / 'main' / PKG / 'RetroKeys.java'), str(SRC / 'main' / PKG / 'RetroUnsaved.java'), str(SRC / 'jvmtest' / PKG / 'RetroKeysJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.RetroKeysJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Screens(unittest.TestCase):
    def test_nothing_stays_held_nor_unsaved_without_a_word(self):
        """A button let go over the menu never reaches the game: both screens give all of them up with the focus; and a battery save that was not written is told"""
        for f in SCREENS:
            s = read(f)
            self.assertIn('if (focus) immersive(); else letGo();', s, f)
            self.assertIn('held.sent(e.getAction() == KeyEvent.ACTION_DOWN, ', s, f)
            self.assertIn('play.battery(now, written);', s, f)
            let_go = s[s.index('private void letGo()'):]
            let_go = let_go[:let_go.index('\n    }')]
            self.assertIn('held.axesLetGo()', let_go, f)
            self.assertNotIn('byController', let_go, 'hiding the on-screen buttons clears it: a held stick stayed held behind the menu')
            motion = s[s.index('boolean dispatchGenericMotionEvent'):]
            self.assertLess(motion.index('held.axesSent();'), motion.index('return super.'), f)
        play = read('gba/' + PKG + '/RetroPlay.java')
        self.assertIn('onResume(LifecycleOwner o) { tell(unsaved.show()); autosaveOn(); }', play, 'a notice from onPause is shown when the player is back')
        self.assertIn('isAtLeast(Lifecycle.State.RESUMED)', play)

    def test_both_screens_share_it(self):
        for f in SCREENS:
            s = read(f)
            for w in ('new RetroPlay(this, host, ', 'play.game(', 'play.started(view, battery.bytes());', 'play.stopped();', 'play.menu(items, acts)'):
                self.assertIn(w, s, f)
            for w in ('serializeState', 'setFrameSpeed'):   # nothing of its own beside it
                self.assertNotIn(w, s, f)

    def test_buttons_on_the_second_screen(self):
        """RetroPanel: off until the player asks, only on the device's own second screen, never the focus, and closed with the game's screen"""
        t = read('gba/' + PKG + '/RetroPanel.java')
        for w in ('getBoolean("panel", false)', 'onStop(LifecycleOwner o) { close(); }', 'boolean playing() { return host.playing(); }', 'SecondWindow.open(a, game,'):   # the window: test_android_second_window.py
            self.assertIn(w, t)
        for f in SCREENS:
            s = read(f)
            for w in ('new RetroPanel(this, play, host, this::menu)', 'panel.started();', 'panel.menu(items, acts);'):
                self.assertIn(w, s, f)
        self.assertIn('if (nds) ndsTwo(); else panel.started();', read(SCREENS[0]), "the DS's lower picture has that screen")

    def test_the_battery_save_first(self):
        """The automatic state notes the battery save on disk, so it is written after it; and the process ends only once it is written"""
        for f in SCREENS:
            s = read(f)
            pause = s[s.index('void onPause()'):]
            self.assertLess(pause.index('saveBattery();'), pause.index('play.left(battery.bytes())'), f)
            self.assertLess(pause.index('play.left('), pause.index('super.onPause();'), f)
            end = s[s.index('void onDestroy()'):]
            self.assertLess(end.index('play.close();'), end.index('killProcess'), f)

    def test_the_next_game_waits_for_the_process(self):
        """GbaRelaunch waits longer than the open game may take to end: the core's state (CORE_MS) and its file (close)"""
        play, wait = read('gba/' + PKG + '/RetroPlay.java'), read('gba/' + PKG + '/GbaRelaunch.java')
        core = int(re.search(r'CORE_MS = (\d+)', play)[1])
        close = int(re.search(r'awaitTermination\((\d+), TimeUnit\.SECONDS\)', play)[1]) * 1000
        self.assertGreater(int(re.search(r'WAIT_MS = ([\d_]+)', wait)[1].replace('_', '')), core + close)

    def test_a_game_from_the_list_waits_too(self):
        """A game tapped just after another was closed: every start goes through RetroEnding, which hands it to GbaRelaunch while the old process ends"""
        start, end = read('main/' + PKG + '/OtherGames.java'), read('main/' + PKG + '/RetroEnding.java')
        self.assertIn('i = RetroEnding.through(a, i);', start)
        self.assertEqual(start.count('startActivity('), 1)
        self.assertIn('"dev.nxnative.android.GbaRelaunch"', end)
        key = re.search(r'String SCREEN = "(\w+)"', read('gba/' + PKG + '/GbaRelaunch.java'))[1]
        self.assertIn('putExtra("%s", N64.SCREEN)' % key, end)

    def test_a_state_not_offered_stays_for_a_while(self):
        s = read('gba/' + PKG + '/RetroPlay.java')
        self.assertIn('else { declined = i != null && !i.broken; ready = true; }', s[s.index('void started('):s.index('void stopped(')])

    def test_every_console_says_which_game(self):
        self.assertEqual(len(re.findall(r'play\.game\(', read(SCREENS[0]))), 3)   # a cartridge, a DS game, a disc

    def test_never_loaded_without_a_yes(self):
        s = read('gba/' + PKG + '/RetroPlay.java')
        self.assertEqual(s.count('unserializeState('), 1)
        ask = s[s.index('private void ask('):s.index('private void resume(')]
        self.assertIn('if (yes[0]) resume(s, 4); else { declined = true; ready = true; }', ask)
        self.assertIn('if (!ready ||', s[s.index('private void leave()'):])   # an unanswered question keeps the state there is
        self.assertNotIn('.srm', s)

    def test_the_core_on_its_own_thread(self):
        s = read('gba/' + PKG + '/RetroPlay.java')
        for call in re.findall(r'.*serializeState\(.*', s):
            self.assertIn('core(() -> v.', call)

    def test_texts(self):
        s = read('gba/' + PKG + '/RetroPlay.java')
        texts = set()
        for call in re.findall(r'(?:Lang\.(?:any|format)\(a, |question\(|String why = )(.*)', s):
            texts |= set(re.findall(r'"((?:[^"\\]|\\.)*)"', call))
        texts = {t for t in texts if t[:1].isupper()}
        self.assertGreater(len(texts), 20)
        for lang in ('es', 'pt'):
            keys = {line.split('\t', 1)[0] for line in read('main/assets/3decker-nx/i18n/' + lang + '.tsv').splitlines() if '\t' in line}
            self.assertEqual(sorted(texts - keys), [], lang)


if __name__ == '__main__':
    unittest.main()
