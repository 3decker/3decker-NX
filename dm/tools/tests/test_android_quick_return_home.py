"""Small things seen on the phone with 2.0.7, by what the sources say: Home names a Switch 2 game that is still open; Back from its page goes to the Home it was opened
from; a Settings section draws the whole window; an old screen's late end hands the second screen and the game's service over; a 32-bit game's page says a code cheat
is not possible. The end of a 32-bit main's code is read by the app's own method (skipped without a JDK)."""
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

ROOT = Path(__file__).resolve().parents[3]
J = ROOT / 'android/app/src/main/java/dev'


def method(s, head):
    i = s.index(head)
    n, j = 0, s.index('{', i)
    while True:
        n += {'{': 1, '}': -1}.get(s[j], 0)
        j += 1
        if n == 0:
            return s[i:j]


def read(p):
    return p.read_text(encoding='utf-8')


class Sources(unittest.TestCase):
    def test_home_names_an_open_switch2_game(self):
        last = method(read(J / 'nxnative/android/HomeFront.java'), 'private void lastPlayed() {')
        self.assertIn('GameReturn.runningSwitch2(a)', last)
        self.assertIn('boolean back = mine ? s1[0].equalsIgnoreCase(open) : back2;', last)
        run = method(read(J / 'peanuts/GameReturn.java'), 'public static String runningSwitch2(')
        for x in ('"s2"', '"last-exit.txt"', '"running".equals(rec.get("state"))', 'processAlive(c, GAME_PROCESS + "_s2", pid)'):
            self.assertIn(x, run)
        self.assertIn("PROCESSES = ['game',", read(ROOT / 'android/s2lib/import_s2.py'))   # renamed :game_s2 in the APK
        self.assertIn('c.getFilesDir(), "last-exit.txt"', read(ROOT / 's2/android/app/src/main/java/dev/nxnative/android/ExitWatch.java'))

    def test_back_from_a_page_opened_on_home(self):
        s = read(ROOT / 's2/android/app/src/main/java/dev/nxnative/android/MainActivity.java')
        self.assertIn('if (pageOnly) { pageOnly = false; finish(); } else page(false);', method(s, 'private void leaveGamePage() {'))
        self.assertIn('settingsGame != null) leaveGamePage();', method(s, 'public void onBackPressed() {'))
        self.assertIn('this::gameSettingsAgain, this::leaveGamePage)', s)
        self.assertIn('manage(found); pageOnly = true;', s)
        self.assertIn('pageOnly = false;', method(s, 'void page(boolean settings) {'))

    def test_a_section_draws_the_window(self):
        s = read(J / 'peanuts/ui/SettingsPage.java')
        for head in ('private static void showHub(boolean animate) {', 'private static void show(String key, boolean animate) {'):
            m = method(s, head)
            self.assertLess(m.index('redraw();'), m.index('Motion.enterPage('))

    def test_an_old_screens_end_hands_over(self):
        end = method(read(J / 'nxnative/android/GameActivity.java'), 'protected void onDestroy() {')
        self.assertNotIn('Companion.stop();   //', end)
        self.assertLess(end.index('Companion.ended(this, newer'), end.index('activeInstance = null'))
        m = method(read(J / 'peanuts/Companion.java'), 'public static void ended(')
        order = [m.index(x) for x in ('if (next == null) { stop(); return; }', 'if (decidingGame != game) return;', 'held = null;', 'end(false);', 'start(next, gameName);')]
        self.assertEqual(order, sorted(order))

    def test_the_page_says_a_code_cheat_is_not_possible(self):
        s = read(J / 'peanuts/mods/CheatsPage.java')
        self.assertIn('return a32 && c.kind == CheatFile.Kind.CODE;', s)
        self.assertIn('&& !m.refused(c)', method(s, 'private static View cheatRow('))
        self.assertIn('m.refused(c) ? "Not possible here"', method(s, 'private static void chips('))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'a JDK required')
class CodeEnd(unittest.TestCase):
    def test_text_end(self):
        m = method(read(J / 'nxnative/android/CheatsBridge.java'), 'static long textEnd32(File f) {')
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / 'T.java').write_text('import java.io.*;\nclass T { ' + m + ' public static void main(String[] a) { for (String x : a) System.out.println(textEnd32(new File(x))); } }', encoding='utf-8')
            head = struct.pack('<4s7I', b'A32C', 2, 0x1000, 64, 0, 0x4000, 0, 0)
            (d / 'good').write_bytes(head + bytes(64)); (d / 'other').write_bytes(b'XXXX' + head[4:]); (d / 'short').write_bytes(head[:20])
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', td, str(d / 'T.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', td, 'T'] + [str(d / x) for x in ('good', 'other', 'short', 'none')], capture_output=True, text=True)
            self.assertEqual(r.stdout.split(), [str(0x1000 + 4 * 0x4000), '-1', '-1', '-1'], r.stderr)


if __name__ == '__main__':
    unittest.main()
