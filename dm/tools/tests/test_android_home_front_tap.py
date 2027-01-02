"""Home's front (HomeFront): a tap on another console's cover, or on any cover of All, does what Settings › Library › Tap a game to play it says, as All consoles' tap: off (the default) opens
the game's page, on plays it; the hold's menu offers the other one; the card of the game played last plays either way. HomeFront's own methods with
stand-ins for what they call; skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

J = Path(__file__).resolve().parents[3] / 'android/app/src/main/java'


def read(name):
    return (J / name).read_text(encoding='utf-8')


def method(s, head):
    """A method's source, from its head to the brace that closes it (these methods hold no brace in a string)"""
    i = s.index(head)
    n, j = 0, s.index('{', i)
    while True:
        n += {'{': 1, '}': -1}.get(s[j], 0)
        j += 1
        if n == 0:
            return s[i:j]


FRONT = read('dev/nxnative/android/HomeFront.java')
ALL = read('dev/nxnative/android/AllGamesActivity.java')

STUBS = {
    'dev/peanuts/PeanutsPrefs.java': 'package dev.peanuts; public class PeanutsPrefs { public static boolean on; public static boolean tapPlays(Object c) { return on; } }',
    'dev/peanuts/ui/GameAreas.java': 'package dev.peanuts.ui; public class GameAreas { public static final String BUILD = "build"; }',
}

T = """package dev.nxnative.android;
class Said { static String s = ""; static void a(String x) { s += x; } }
class Act { void startActivity(String i) { Said.a(i); } }
class S2 { String titleId = "0400"; boolean can = true; boolean canPlay(Act a) { return can; } String start(Act a) { return "play s2"; } }
class ShortcutKeys { static final String SWITCH2 = "switch2"; }
class UpdateRestoreUi { static boolean half; static Object holds(Act a, String console, String id) { if (half) Said.a("held " + console); return half ? "" : null; } }
class Library { static boolean has = true; static boolean playGame(Act a, String id) { if (has) Said.a("play " + id); return has; } }
class SwitchGamesPort { static void open(Act a, String id) { Said.a("page " + id + " build"); } }
class GamePagePort { static void open(Act a, String id, String area) { Said.a("page " + id + " " + area); } }
class OtherGames { static void start(Act a, String g) { Said.a("play " + g); } }
class AllGamesActivity {
    static void s2Page(Act a, S2 g) { Said.a("page s2"); }
    static void openPage(Act a, String console, String key) { Said.a("page " + key); }
}
class Entry { String switchId, other, console = "c", key = "k"; boolean ready = true; S2 s2; }
class T {
    final Act a = new Act();
    @METHODS@
    static void is(Entry e, boolean on, String want) {
        dev.peanuts.PeanutsPrefs.on = on; Said.s = ""; new T().tap(e);
        if (!Said.s.equals(want)) throw new AssertionError("on " + on + ": " + Said.s + ", not " + want);
    }
    static void cont(Entry e, String want) {
        dev.peanuts.PeanutsPrefs.on = false; Said.s = ""; new T().play(e);
        if (!Said.s.equals(want)) throw new AssertionError("Continue: " + Said.s + ", not " + want);
    }
    public static void main(String[] x) {
        Entry one = new Entry(); one.switchId = "0100"; Entry raw = new Entry(); raw.switchId = "0200"; raw.ready = false;
        Entry two = new Entry(); two.s2 = new S2(); Entry gb = new Entry(); gb.other = "gb";
        is(one, false, "page 0100 null"); is(raw, false, "page 0200 build"); is(two, false, "page s2"); is(gb, false, "page k");
        is(one, true, "play 0100"); is(two, true, "play s2"); is(gb, true, "play gb");
        cont(one, "play 0100"); cont(two, "play s2"); cont(gb, "play gb");
        UpdateRestoreUi.half = true; is(two, true, "held switch2"); UpdateRestoreUi.half = false;   // its save is half restored
        Library.has = false; is(raw, true, "page 0200 build"); two.s2.can = false; is(two, true, "page s2");
        System.out.println("ok");
    }
}
"""


class HomeFrontTap(unittest.TestCase):
    def test_the_tile_asks_the_setting(self):
        tile = method(FRONT, 'private View tile(Entry e)')
        self.assertIn('v.setOnClickListener(x -> tap(e));', tile)
        self.assertNotIn('play(e)', tile)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_run(self):
        methods = '\n'.join(method(FRONT, 'private void %s(Entry e)' % m) for m in ('tap', 'page', 'play'))
        files = {**STUBS, 'dev/nxnative/android/T.java': T.replace('@METHODS@', methods)}
        with tempfile.TemporaryDirectory(prefix='fronttap_') as t:
            for name, code in files.items():
                Path(t, 's', name).parent.mkdir(parents=True, exist_ok=True)
                Path(t, 's', name).write_text(code, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), *(str(Path(t, 's', n)) for n in files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.T'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])

    def test_the_hold_offers_the_other_one(self):
        self.assertIn('v.setOnLongClickListener(x -> { AllGamesActivity.openMenu(a, e.console, e.key); return true; });', method(FRONT, 'private View tile(Entry e)'))
        menu = method(ALL, 'private void menu(Item it)')
        self.assertIn('boolean plays = dev.peanuts.PeanutsPrefs.tapPlays(this);', menu)
        self.assertIn('else if (!plays) open(it);', menu)

    def test_all_consoles_opens_the_page_asked_for(self):
        self.assertIn('.putExtra(PAGE, key)', method(ALL, 'static void openPage(Activity a, String console, String key)'))
        self.assertRegex(ALL, r'getIntent\(\)\.getStringExtra\(PAGE\);[^\n]*\n\s*if \(tapped != null\) for \(Item it : items\) if \(it\.key\.equals\(tapped\)\) \{ tapPage\(it\); break; \}')
        key = r'key = (g\.console \+ ":" \+ g\.path);'   # the same key on both sides, or the page would not be found
        self.assertEqual(re.search(key, FRONT).group(1), re.search(key, ALL).group(1))

    def test_the_last_game_plays(self):
        self.assertIn('Runnable go = mine ? () -> Library.playGame(a, s1[0]) : () -> play(e);', method(FRONT, 'private void lastPlayed()'))


if __name__ == '__main__':
    unittest.main()
