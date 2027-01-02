"""3DECKER-NX (issue #157): "Prepare without this DLC" on the card of a build that one DLC's file stopped. The rules are dev.peanuts.build.LeftDlc (LeftDlcJvmTest); the
source checks say that it waits for the tap, that the cards offer it, and that every way to a build reads the same choice."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

APP = REPO / 'android/app/src'
PN = APP / 'main/java/dev/peanuts'
SRC = [PN / 'build' / n for n in ('LeftDlc.java', 'Reimport.java', 'FileChoice.java', 'Compressed.java', 'BuildListener.java')]
TEST = APP / 'jvmtest/java/dev/peanuts/build/LeftDlcJvmTest.java'


def read(p): return (PN / p).read_text(encoding='utf-8')


def method(src, head):
    b = src[src.index(head):]
    return b[:b.index('\n    }\n') + 7]


GATE = '''package dev.nxnative.android;
public final class ApkGate { public static boolean asks; public static void ask(android.app.Activity a, String id, String what, Runnable go) { if (!asks) go.run(); } }'''
# the questions a player meets are kept, not answered: the test taps one of their buttons, or none
FAKES = r'''package dev.peanuts.ui;
import android.app.*; import android.view.View; import dev.peanuts.build.*; import java.io.File; import java.util.*;
class Haptics { enum Word { REJECT, HEAVY, CLICK } static void play(View v, Word w) {} }
class Toast { static final int LENGTH_LONG = 1; void show() {} }
class Toasts { static Toast makeText(Activity a, String s, int n) { return new Toast(); } }
class Lang { static String any(Activity a, String s) { return s; } }
class UpdateFound { static class Found {} static boolean takesWhatItNamed(Found f, long a, long b) { return false; } }
class CompanionPort { static class Item {} static Item forTitle(Object o, Object t) { return null; } }
class LibraryScanner {
    static class Source { boolean nup; boolean joined; long version; boolean canReimport() { return nup; } boolean needsImport() { return !nup; } }
    static class Title { String titleId = "010078D000F88000", name = "Kart"; Source base = new Source(); List<Source> updates = new ArrayList<>(); }
}
class PeanutsPrefs {
    static List<String> skip = new ArrayList<>(), bad = new ArrayList<>();
    static List<String> skipDlc(Activity a, String t) { return skip; } static void skipDlc(Activity a, String t, List<String> l) { skip = l; }
    static List<String> badDlc(Activity a, String t) { return bad; } static void badDlc(Activity a, String t, List<String> l) { bad = l; }
}
class PUi { static void confirmDanger(Activity a, String title, String m, String yes, Runnable r) { Sheet.open = title; Sheet.yes = r; } }
class Sheet extends AlertDialog.Builder {
    static String open; static Runnable yes;
    Sheet(Activity a) { open = null; yes = null; }
    public Sheet setTitle(String s) { open = s; return this; } public Sheet setMessage(String s) { return this; }
    public Sheet setPositiveButton(String s, AlertDialog.Tap t) { return this; } public Sheet setNegativeButton(String s, AlertDialog.Tap t) { return this; }
    public Sheet setNeutralButton(String s, AlertDialog.Tap t) { yes = () -> t.tap(null, 0); return this; } public void show() {}
}
class Library {
    static boolean runs, takes = true, queues; static String no; FileChoice built; boolean building; static boolean waits;
    static Object catalogNow() { return null; } static boolean runs(String t) { return runs; } static Object queued(String t) { return waits ? "" : null; }
    boolean building(String t) { return building; }
    String startBuild(GameSheet.State s) { if (no != null) return no; if (runs) { building = true; return null; } if (!takes) return null; built = s.take; if (queues) waits = true; else building = true; return null; }
}
public final class GameSheet {
    static class State { File base, update, nup, replaceNup; boolean needsImport, buildAnyway, deleteOldFirst; long updateVersion; List<File> dlcs = new ArrayList<>(); FileChoice take; }
    static final String A = "010078D000F8900A"; static boolean full;
    static FileChoice choice(Activity a, LibraryScanner.Title t) { return new FileChoice(FileChoice.ANY, PeanutsPrefs.skip); }
    static State resumeState(Activity a, LibraryScanner.Title t, CompanionPort.Item c) { return resumeState(a, t, c, choice(a, t)); }
    static State resumeState(Activity a, LibraryScanner.Title t, CompanionPort.Item c, FileChoice f) { State s = new State(); s.take = f; return s; }
    static Reimport.Plan plan(Activity a, LibraryScanner.Title t) { return plan(a, t, choice(a, t)); }
    static Reimport.Plan plan(Activity a, LibraryScanner.Title t, FileChoice f) {
        Reimport.Plan p = new Reimport.Plan(); p.nup = new File("x/Kart.nup"); p.base = new File("Kart.nsp"); p.take = f; p.oldBytes = 9; p.needBytes = 9; p.freeBytes = full ? 0 : 99; return p;
    }
@CUT@
    /** taps: how many of the questions get their yes; then the screen is gone (Cancel, Back or the app closed: no code of ours runs) */
    static void end(String what, boolean nup, int taps, String... out) throws Exception {
        PeanutsPrefs.skip = new ArrayList<>(Arrays.asList(out)); PeanutsPrefs.bad = new ArrayList<>(); Sheet.open = null; Sheet.yes = null;
        LibraryScanner.Title t = new LibraryScanner.Title(); t.base.nup = nup; Library lib = new Library();
        File f = File.createTempFile("dlc", ".nsp"); f.deleteOnExit();
        leaveOut(new Activity(), lib, t, A, Collections.singletonList(new Reimport.Part(Reimport.DLC, A, 0, f)));
        for (int i = 0; i < taps; i++) { Runnable y = Sheet.yes; Sheet.yes = null; if (y == null) throw new AssertionError(what + ": no question " + i); y.run(); }
        System.out.println(what + " = " + PeanutsPrefs.skip + " " + (PeanutsPrefs.bad.isEmpty() ? "[]" : "[note]") + " built " + (lib.built == null ? "[]" : lib.built.without));
        Library.runs = Library.queues = Library.waits = full = dev.nxnative.android.ApkGate.asks = false; Library.takes = true; Library.no = null;
    }
    public static void main(String[] x) throws Exception {
        end("nup confirmed", true, 1); end("nup cancel", true, 0); end("nup back", true, 0); end("nup app closed", true, 0);
        full = true; end("room closed", true, 0); full = true; end("room cancel", true, 1); full = true; end("room confirmed", true, 2);
        dev.nxnative.android.ApkGate.asks = true; end("nup driver question left", true, 0); dev.nxnative.android.ApkGate.asks = true; end("new driver question left", false, 0);
        Library.no = "keys"; end("nup refused", true, 1); Library.no = "keys"; end("new refused", false, 0);
        Library.runs = true; end("nup running", true, 1); Library.runs = true; end("new running", false, 0);
        Library.takes = false; end("nup not taken", true, 1); Library.takes = false; end("new not taken", false, 0);
        end("new", false, 0); Library.queues = true; end("new queued", false, 0);
        end("another left out stays", true, 0, "010078D000F89017"); end("another left out, confirmed", true, 1, "010078D000F89017");
    }
}
'''
ANDROID = '''package android.app;
public class Activity { public static class W { public android.view.View getDecorView() { return null; } } public W getWindow() { return new W(); } }'''
DIALOG = '''package android.app;
public class AlertDialog { public interface Tap { void tap(Object d, int w); }
    public abstract static class Builder { public abstract Builder setNeutralButton(String s, Tap t); public abstract void show(); } }'''


class LeftDlc(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, *map(str, SRC), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.peanuts.build.LeftDlcJvmTest', d + '/files'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_only_after_the_tap(self):
        g = read('ui/GameSheet.java')
        body = method(g, 'static View withoutDlc(')
        self.assertIn('v -> leaveOut(a, lib, t, id, files)', body)
        self.assertNotIn('skipDlc(a, t.titleId, ', body)
        for w in ('delete', 'rename'): self.assertNotIn(w, (body + method(g, 'private static void leaveOut(')).lower())
        self.assertIn('A save that already used this DLC may need it, so keep a copy of that save first.', body)
        self.assertIn('The game is prepared with this DLC now', body)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_marked_only_when_accepted(self):
        """GameSheet's own lines of the tap and of Import again, with made-up dialogs and a made-up queue: the mark is stored when a preparation was accepted, and
        in no other end of a question (Cancel, Back, the app closed with it open), so what goes in later is what went in before"""
        g = read('ui/GameSheet.java')
        cut = '\n'.join(method(g, m) for m in ('private static void leaveOut(', 'static void importAgain(Activity a, Library lib, LibraryScanner.Title t, CompanionPort.Item companion, Runnable started, UpdateFound.Found named, boolean anyway)',
                         'private static void importAgain(', 'private static void importAgainAsked(', 'static String reimport(', 'private static void startImport('))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'GameSheet.java'
            f.write_text(FAKES.replace('@CUT@', cut), encoding='utf-8')
            more = []
            for name, text in (('ApkGate', GATE), ('Activity', ANDROID), ('AlertDialog', DIALOG), ('View', 'package android.view; public class View {}')):
                more.append(str(Path(d) / (name + '.java')))
                Path(more[-1]).write_text(text, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d + '/c', *map(str, SRC), str(f), *more], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d + '/c', 'dev.peanuts.ui.GameSheet'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            end = dict(l.split(' = ', 1) for l in r.stdout.splitlines())
        # Cancel has no code of its own, and nothing hears the question go: Cancel, Back and the app closed all leave its yes untapped
        ask = method(read('ui/PUi.java'), 'public static void confirmDanger(')
        self.assertIn('.setNegativeButton("Cancel", null)', ask)
        for w in ('OnCancel', 'OnDismiss'): self.assertNotIn(w, ask)
        A, no, yes = '010078D000F8900A', '[] [] built []', '[010078D000F8900A] [note] built [010078D000F8900A]'
        self.assertEqual(end, {
            # the game has its .nup: Import again asks
            'nup confirmed': yes, 'nup cancel': no, 'nup back': no, 'nup app closed': no,
            # no room beside the old file: the second question, and its own
            'room closed': no, 'room cancel': no, 'room confirmed': yes,
            # a question before those (this phone's driver), for both kinds of game
            'nup driver question left': no, 'new driver question left': no,
            # refused: no keys, running already; the pipeline says no in its own dialog
            'nup refused': no, 'new refused': no, 'nup running': no, 'new running': no, 'nup not taken': no, 'new not taken': no,
            # a game not prepared yet: the tap is the yes
            'new': yes, 'new queued': yes,
            'another left out stays': '[010078D000F89017] [] built []', 'another left out, confirmed': f'[010078D000F89017, {A}] [note] built [{A}, 010078D000F89017]'})

    def test_where_it_is(self):
        self.assertIn('b.failed ? GameSheet.withoutDlc(a, this, t, b.code, b.error) : null', read('ui/Library.java'))
        self.assertIn('r.mods ? null : GameSheet.withoutDlc(a, lib, t, code, r.message)', read('ui/BuildsPage.java'))

    def test_every_way_to_a_build(self):
        g = read('ui/GameSheet.java')
        self.assertIn('new FileChoice(LibraryScanner.takeUpdate(a, t), skipped(a, t))', g)
        self.assertEqual(g.count('LeftDlc.noted(bad, '), 2, 'a build and Import again: the good file first')
        self.assertIn('if (c.dlc(id)) notes = LeftDlc.forgotten(notes, id);', g, 'left out on the page: stays out')


if __name__ == '__main__':
    unittest.main()
