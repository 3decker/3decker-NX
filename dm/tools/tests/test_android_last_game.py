"""Home's Continue at a cold start (LastGame, HomeFront.lastPlayed): until the other consoles' games are read it showed the Switch 1 game played last, and a quick tap opened that one though
a Switch 2 game was played after it. Now the last game of any console is noted when it starts and shown at once; with no note the card waits. LastGame itself and HomeFront's own methods
run on a JVM with stand-ins for what they call; skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS
from test_android_home_front_tap import ALL, FRONT, method, read

P = 'dev/nxnative/android/'
STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { }',
    'android/os/SystemClock.java': 'package android.os; public class SystemClock { public static long now = 1000; public static long uptimeMillis() { return now; } }',
    'dev/peanuts/GameReturn.java': '''package dev.peanuts; public class GameReturn { public static String one, two;
    public static String running(Object a) { return one; } public static String runningSwitch2(Object a) { return two; } }''',
    P + 'Prefs.java': '''package dev.nxnative.android; import java.util.*;
class Prefs { static final Map<String, String> M = new HashMap<>(); static int writes; static Prefs of(Object c) { return new Prefs(); }
    String getString(String k, String d) { return M.getOrDefault(k, d); } Prefs edit() { return this; } void apply() { writes++; }
    Prefs putString(String k, String v) { M.put(k, v); return this; } Prefs remove(String k) { M.remove(k); return this; } }''',
    P + 'AllGamesActivity.java': '''package dev.nxnative.android; import java.util.*;
class AllGamesActivity { static final String SWITCH = "switch", SWITCH2 = "switch2"; static List<S2Game> list = new ArrayList<>();
    static List<S2Game> s2Games(Object c) { return list; }
    static class S2Game { String titleId, pack, name; long used; S2Game(String t, String p, String n, long u) { titleId = t; pack = p; name = n; used = u; }
        boolean canPlay(Object c) { return true; }
        LastGame noted(long at) { return new LastGame(at, "s2:" + titleId + "|" + pack, SWITCH2, "Switch 2", name); } } }''',
}

T = r'''package dev.nxnative.android;
import java.util.*;
import android.content.Context;
class Bitmap { }
class View { static final int INVISIBLE = 4; int vis; String what; Runnable go; void setVisibility(int v) { vis = v; } void requestFocus() { } }
class Group extends View { List<View> in = new ArrayList<>(); boolean hasFocus() { return false; } void removeAllViews() { in.clear(); } void addView(View v, Object o) { in.add(v); } View getChildAt(int i) { return in.get(i); } }
class Act extends android.content.Context { boolean front = true; boolean hasWindowFocus() { return front; } Context getApplicationContext() { return this; } void runOnUiThread(Runnable r) { } }
class S2 { static boolean present() { return true; } }
class Ui { static int dp(Object a, int n) { return n; } }
class Library { static String[] last; static String[] continueGame(Object a) { return last; } static boolean playGame(Object a, String id) { T.played += "1:" + id + " "; return true; } }
class SwitchGamesPort { static Bitmap cover(String id) { return null; } }
class Entry { String key, console, kind, name; long last; AllGamesActivity.S2Game s2;
    Entry(AllGamesActivity.S2Game g) { s2 = g; key = "s2:" + g.titleId + "|" + g.pack; console = "switch2"; kind = "Switch 2"; name = g.name; last = g.used; }
    Entry(String key, String console, String name, long last) { this.key = key; this.console = console; this.kind = console; this.name = name; this.last = last; } }
class T {
    static String played = "";
    static List<Entry> games; static boolean failed; static String wanted; static long wantedAt; static final long WANTED_MS = 15_000;
    static final Map<String, Bitmap> PICTURES = new HashMap<>();
    static List<String> shown;
    static T current;
    final Act a = new Act(); final Group hero = new Group(); String heroKey = "";
    static List<String> consoles(Object c) { return shown; }
    void room() { } Object fill(int n) { return null; } static Bitmap picture(Object c, Entry e, int px) { return null; }
    void play(Entry e) { played += e.key + " "; }
    View heroCard(String name, String console, Bitmap cover, boolean back, Runnable go) { View v = new View(); v.what = name + "/" + console + (back ? "/open" : ""); v.go = go; return v; }
    @METHODS@

    /** A new start of the app: nothing read yet, the settings kept */
    static T cold() { games = null; failed = false; wanted = null; played = ""; current = null; T t = new T(); t.lastPlayed(); return t; }
    void read(Entry... e) { games = List.of(e); lastPlayed(); wanted(); }
    void failedRead() { failed = true; wanted = null; lastPlayed(); }
    String card() { return hero.in.isEmpty() ? "none" : hero.in.get(0).vis == View.INVISIBLE ? "wait" : hero.in.get(0).what; }
    void tap() { if (hero.in.get(0).vis != View.INVISIBLE) hero.in.get(0).go.run(); }
    static void is(String what, Object got, Object want) { if (!Objects.equals(got, want)) throw new AssertionError(what + ": " + got + ", not " + want); }
    static void reset() { Prefs.M.clear(); Library.last = new String[] {"0100", "Odyssey", "100"}; dev.peanuts.GameReturn.one = dev.peanuts.GameReturn.two = null;
        shown = new ArrayList<>(List.of("switch", "switch2", "gba")); AllGamesActivity.list.clear(); }

    public static void main(String[] x) {
        android.content.Context c = new android.content.Context();
        AllGamesActivity.S2Game kart = new AllGamesActivity.S2Game("0400AB", "/p/kart", "Mario\tKart", 200);
        Entry k = new Entry(kart), gb = new Entry("gba:/r/a.gb", "gba", "Tetris", 300);

        reset();   // the report: Odyssey, then Mario Kart, then a cold start and a quick tap
        LastGame.keep(c, kart.noted(200));
        T t = cold();
        is("cold", t.card(), "Mario Kart/Switch 2");
        t.tap(); is("tapped before the read", played, "");
        t.read(k); is("once read", played, "s2:0400AB|/p/kart "); is("card after", t.card(), "Mario\tKart/Switch 2");
        t.wanted(); is("only once", played, "s2:0400AB|/p/kart ");
        t = cold(); t.read(k); is("no tap, nothing starts", played, ""); t.tap(); is("a tap after the read", played, "s2:0400AB|/p/kart ");

        t = cold(); t.tap(); android.os.SystemClock.now += 15_001; t.read(k); is("a tap too long ago", played, "");
        t = cold(); t.tap(); t.a.front = false; t.read(k); is("Home no longer in front", played, "");

        // a game since removed: its card until the read, a tap starts nothing, and it is not noted any more
        t = cold(); is("removed, early", t.card(), "Mario Kart/Switch 2"); t.tap(); t.read(); is("removed, tapped", played, ""); is("removed, read", t.card(), "Odyssey/Switch 1");
        t = cold(); is("removed, next start", t.card(), "Odyssey/Switch 1"); t.tap(); is("and it plays", played, "1:0100 ");
        reset(); Library.last = null; LastGame.keep(c, kart.noted(200));
        t = cold(); t.read(); is("removed, no other", t.card(), "none"); is("its note too", Prefs.M.size(), 0); is("next start", cold().card(), "none");

        reset();   // an install from before: no note. Not Switch 1's game: the card waits, then the note is there
        t = cold(); is("old install", t.card(), "wait"); t.tap(); is("nothing to tap", played, ""); t.read(k); is("old install, read", t.card(), "Mario\tKart/Switch 2");
        is("old install, second start", cold().card(), "Mario Kart/Switch 2");
        reset(); t = cold(); t.read(); is("only Switch 1", t.card(), "Odyssey/Switch 1"); is("only Switch 1, second start", cold().card(), "Odyssey/Switch 1");
        reset(); Library.last = null; is("nothing played", cold().card(), "none");
        reset(); Prefs.M.put("front_last_game", "what"); is("a note that is not one", cold().card(), "wait");

        reset(); LastGame.keep(c, kart.noted(200)); Library.last[2] = "250"; is("Switch 1 played after it", cold().card(), "Odyssey/Switch 1");
        Library.last[2] = "x"; t = cold(); is("a time that is not one", t.card(), "Mario Kart/Switch 2"); t.read(k); is("and read", t.card(), "Mario\tKart/Switch 2"); t.read(); is("and alone", t.card(), "Odyssey/Switch 1");
        reset(); LastGame.keep(c, kart.noted(200)); shown.remove("switch2"); is("its console hidden", cold().card(), "wait");
        reset(); LastGame.keep(c, kart.noted(200)); t = cold(); t.tap(); t.failedRead(); is("a read that fails", t.card(), "Odyssey/Switch 1"); is("it starts nothing", played, "");
        is("the note is kept", LastGame.read(c).name, "Mario Kart");
        reset(); Library.last = null; LastGame.keep(c, kart.noted(200)); t = cold(); t.failedRead(); is("fails, no Switch 1", t.card(), "none"); is("kept too", LastGame.read(c).name, "Mario Kart");

        reset(); LastGame.keep(c, kart.noted(200)); dev.peanuts.GameReturn.two = "0400ab"; is("still open", cold().card(), "Mario Kart/Switch 2/open");
        dev.peanuts.GameReturn.two = "0400CD"; is("another one still open", cold().card(), "wait");
        reset(); LastGame.keep(c, kart.noted(200)); dev.peanuts.GameReturn.one = "0100"; is("Switch 1's still open", cold().card(), "Odyssey/Switch 1/open");

        reset(); t = cold(); t.read(k, gb); is("another console", t.card(), "Tetris/gba"); is("another console, next start", cold().card(), "Tetris/gba");

        // a start that did not go through the lists (a shortcut): noted from the game's process, the pack played last; the same start is not noted twice
        reset(); AllGamesActivity.list.add(new AllGamesActivity.S2Game("0400AB", "/p/old", "Kart old", 5)); AllGamesActivity.list.add(kart);
        LastGame.played2(c, "0400ab"); is("a shortcut", LastGame.read(c).key, "s2:0400AB|/p/kart");
        int w = Prefs.writes; LastGame.played2(c, "0400AB"); is("once", Prefs.writes, w);
        LastGame.played2(c, "0999"); LastGame.played2(c, null); is("not in the list", LastGame.read(c).key, "s2:0400AB|/p/kart");
        w = Prefs.writes; LastGame.keep(c, LastGame.read(c)); is("the same is not written again", Prefs.writes, w);
        System.out.println("ok");
    }
}
'''


class LastGameTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_run(self):
        methods = '\n'.join(method(FRONT, h) for h in ('private void lastPlayed()', 'private void note(', 'private boolean early(', 'private void wanted()'))
        files = {**STUBS, P + 'LastGame.java': read(P + 'LastGame.java'), P + 'T.java': T.replace('@METHODS@', methods)}
        with tempfile.TemporaryDirectory(prefix='lastgame_') as t:
            for name, code in files.items():
                Path(t, 's', name).parent.mkdir(parents=True, exist_ok=True)
                Path(t, 's', name).write_text(code, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), *(str(Path(t, 's', n)) for n in files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.T'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])

    def test_every_start_is_noted(self):
        self.assertIn('LastGame.keep(c, noted(now));', method(ALL, 'Intent start(android.content.Context c)'))
        other = read(P + 'OtherGames.java')
        self.assertEqual(other.count('AllGamesPlay.starting('), other.count('LastGame.keep('))
        self.assertIn('LastGame.played2(c, x[0]);', read(P + 'S2.java'))

    def test_a_tap_before_the_read_waits_for_it(self):
        r = method(FRONT, 'static void read(MainActivity a)')
        self.assertLess(r.index('f.fresh(same);'), r.index('f.wanted();'))
        self.assertIn('if (list == null) { failed = true; wanted = null;', r)

    def test_a_folder_taken_out_is_still_given_back(self):   # the note names the game's file, which is in the folder: it must not count as a use of it
        self.assertIn('if (!LastGame.PREF.equals(e.getKey()) && mentions(e.getValue(), tree)) return;', method(read(P + 'Gba.java'), 'static void release(Context c, String tree)'))

    def test_the_consoles_sheet_waits_too(self):
        s = read(P + 'ConsolesSheet.java')
        self.assertIn('!= LastGame.SWITCH1) continueRow.setVisibility(View.INVISIBLE);', s)
        self.assertIn('if (found != last || continueRow.getVisibility() == View.INVISIBLE) showLast(found);', s)


if __name__ == '__main__':
    unittest.main()
