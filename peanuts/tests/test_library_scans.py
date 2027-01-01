"""Home's library (dev.peanuts.ui.Library) loses no scan and no game a scan found: one asked for while another runs follows it, a scan's games go to the Home that shows
when it ends (Android makes the screen again for a fold or the dark mode) or to the next one, and folders set before All files access was given are read once it is.
Library.java's own scan, rescan, changed, cleared, resumed and fill's start of a scan, cut out at test time; the folder walk, the main thread and the rest of the app
stand in. Skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

LIBRARY = REPO / 'android/app/src/main/java/dev/peanuts/ui/Library.java'

HEAD = r'''
import java.io.File; import java.util.*; import java.util.concurrent.*;
class Activity extends android.content.Context {}
class Bitmap {}
class android { static class content { static class Context {} } static class util { static class Log { static void w(String t, String s) {} } } }
class dev { static class peanuts { static class ctl { static class Ctl { static void libraryChanged() {} } } static class launch { static class FrontendFolder { static void changed(Activity a) {} } } }
    static class nxnative { static class android { static class HomeFront { static void gamesFound(Activity a) {} } static class Compat { static boolean access = true; static boolean allFiles() { return access; } }
        static class GamePagePort { static void cleared(Activity a, String id) { System.out.println("page drawn again"); } } } } }
class PeanutsPrefs { static String dir = "games"; static String gameDir(Object a) { return dir; } static boolean setupDone(Activity a) { return true; } static File iconsDir(Activity a) { return new File("none"); } }
class LogoSpark { static class Scan { static void start(Object o) {} static void stop() {} } }
class PackImportUi { static void scanned(Activity a) {} }
class LibrarySettings { static void scanned() {} }
class IconCache { static void setUp(File d, java.util.function.BiConsumer<String, Bitmap> b) {} static boolean has(String id) { return true; } static Bitmap decode(File f) { return null; } static void put(String id, Bitmap b) {} }
class GamePictures { static volatile boolean broken; static void sync(Activity a, List<LibraryScanner.Title> t, List<Upstream.Entry> l) { if (broken) { broken = false; throw new IllegalStateException(); } } }
class GameEnv { static void ensureDefaults(Activity a, String id) {} static void ensureBuildId(Activity a, String id, File f) {} }
class CompanionPort { static class Item {} static void resetNames() {} static List<Item> fetch() { return new ArrayList<>(); } }
class Upstream { static class Entry { String titleId, gameDir; } static List<Entry> games(Activity a) { return new ArrayList<>(); } static void addToList(Activity a, File f, File p, String id, String n) {} }
class LibraryScanner { static boolean switch2New;
    enum Status { READY, BUILD }
    static class Title { String titleId, name; File launch, packDir; Status status = Status.BUILD; Object supportedBuilds, profileBuilds; Title(String n) { titleId = name = n; } }
    static List<String> folder = new ArrayList<>(); static volatile int scans, most; static int running; static volatile boolean broken; static volatile CountDownLatch hold = new CountDownLatch(0);
    LibraryScanner(Activity a) {}
    static synchronized void run(int by) { running += by; most = Math.max(most, running); }
    List<Title> scan() {   // the folders as they are when it starts
        List<Title> t = new ArrayList<>(); if (dev.nxnative.android.Compat.access) for (String s : folder) t.add(new Title(s));
        run(1); scans++;
        try { hold.await(); } catch (InterruptedException e) { throw new AssertionError(e); } finally { run(-1); }
        if (broken) { broken = false; throw new IllegalStateException(); }
        return t;
    }
    static void keep(Activity a, Title t) {} static boolean iconFromBuild(Activity a, String id, String dir) { return false; }
}
public class Library {
    static class Box { boolean isAttachedToWindow() { return false; } void post(Runnable r) { r.run(); } }
    static class Main { void post(Runnable r) { QUEUE.add(r); } }
    static class Row {} static class Build { boolean failed; String titleId; }
    static final Queue<Runnable> QUEUE = new ConcurrentLinkedQueue<>(); static final Main UI = new Main();
    static Library current; static Build build; static List<LibraryScanner.Title> lastTitles = new ArrayList<>(); static List<CompanionPort.Item> catalog; static boolean catalogFetched, everScanned; static int gen;
    static final Set<String> listed = new HashSet<>();
    final Activity a; Box box = new Box(); Runnable refresh = () -> {}; List<LibraryScanner.Title> titles = lastTitles; boolean everScannedHere, checkingPacks; final Map<String, Boolean> companions = new HashMap<>();
    Library(Activity a) { this.a = a; }
    void render() {} void kits() {} List<Row> rows() { return new ArrayList<>(); } void tools(List<Row> r, boolean b) {}
    static Library of(Activity a) { return current != null && current.a == a ? current : null; }
    static void handToRooms(List<LibraryScanner.Title> t) {} static void canonicalAhead(List<LibraryScanner.Title> t, List<Upstream.Entry> l) {} static boolean staleGames(List<Upstream.Entry> l, Activity a) { return false; }
    static boolean listedIn(List<Upstream.Entry> l, LibraryScanner.Title t) { return false; } static boolean otherCopy(List<Upstream.Entry> l, LibraryScanner.Title t) { return false; }
    static File coverFile(Activity a, LibraryScanner.Title t) { return null; } static void landed(String id, Bitmap b) {}
@CUT@
    // ---- what the player and Android do ----
    static Activity open() { Activity a = new Activity(); current = new Library(a); Library l = current;
@FILL@
        return a; }
    static void started(int n) throws Exception { while (LibraryScanner.scans < n) Thread.sleep(1); }
    static void drain() { for (Runnable r; (r = QUEUE.poll()) != null;) r.run(); }
    static void say() throws Exception {   // the main thread's work and the scans, until nothing is left of either
        for (boolean more = true; more;) {
            more = false;
            for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("peanuts-scan")) { t.join(); more = true; }
            if (!QUEUE.isEmpty()) { more = true; drain(); }
        }
        System.out.println((current == null ? "no Home" : "games " + current.titles.size()) + ", scans " + LibraryScanner.scans + ", at once " + LibraryScanner.most);
    }
    static void hold() { LibraryScanner.hold = new CountDownLatch(1); }
    static void go() { LibraryScanner.hold.countDown(); }
    public static void main(String[] x) throws Exception {
        List<String> folder = LibraryScanner.folder; folder.add("One");
        if (x[0].equals("access")) { dev.nxnative.android.Compat.access = false; Activity a = open(); resumed(a); say(); resumed(a); say(); dev.nxnative.android.Compat.access = true; resumed(a); say(); resumed(a); say(); return; }
        if (x[0].startsWith("page")) {   // a page of the app without Home
            Activity p = new Activity(); if (x[0].contains("none")) PeanutsPrefs.dir = null; if (x[0].contains("fails")) LibraryScanner.broken = true;
            hold(); listFor(p); listFor(p); System.out.println(unlisted(null) + " " + listing());
            if (x[0].contains("home")) { started(1); open(); }
            go(); say(); System.out.println(unlisted(null) + " " + lastTitles.size());
            if (x[0].contains("fails")) { listFor(p); say(); System.out.println(unlisted(null) + " " + lastTitles.size()); }
            listFor(p); say(); if (!x[0].contains("none")) { open(); say(); open(); say(); } return;
        }
        if (x[0].equals("first")) { hold(); open(); started(1); open(); go(); say(); return; }   // made again during the app's first scan
        Activity a = open(); say();
        if (x[0].equals("late failure")) {   // what follows the titles fails, when the next scan runs already
            GamePictures.broken = true; rescan(a);
            for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("peanuts-scan")) t.join();
            hold(); Runnable titles = QUEUE.poll(); titles.run(); rescan(a); started(3); drain(); rescan(a); Thread.sleep(50); folder.add("Two"); go(); say(); return;
        }
        hold(); if (x[0].contains("fails")) LibraryScanner.broken = true;
        rescan(a); started(2);
        folder.add("Two");   // after the running scan passed the folder
        if (x[0].contains("clear")) cleared(a, "One", true); else if (!x[0].contains("quiet")) { changed(a); current.scan(); }
        if (x[0].contains("again")) open();
        if (x[0].contains("gone")) { current = null; go(); say(); open(); }
        go(); say();
    }
}
'''


def between(src, first, last):
    at = src.index(first)
    return src[at:src.index(last, at)]


def cuts(src):
    scan = re.search(r'    private (?:static )?boolean scanNext;', src)[0]
    out = re.search(r'    private (?:static )?boolean scanning;[^\n]*\n', src)[0]
    if 'static void resumed(' in src:
        out += between(src, '    private static boolean hadAccess', '    /** MainActivity.onResumeViews')
    out += between(src, '    /** 3DECKER-NX: the folders are being read now. Main thread */', '    /** Home asks for All files access')
    out += between(src, '    private static String cleared;', '    /** A game the scan found: its name')
    out += between(src, scan, '    /**\n     * The lightweight half of')
    return out, next(ln for ln in between(src, 'void fill(Activity a', '    /** Returning from a game page').split('\n') if '!everScanned' in ln)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class LibraryScans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='scans_')
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        cut, fill = cuts(LIBRARY.read_text(encoding='utf-8'))
        (cls.dir / 'Library.java').write_text(HEAD.replace('@CUT@', cut).replace('@FILL@', fill), encoding='utf-8')
        r = javarun.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(cls.dir / 'out'), str(cls.dir / 'Library.java')], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def play(self, case, *want):
        r = javarun.run(['java', '-cp', str(self.dir / 'out'), 'Library', case], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.splitlines(), list(want))

    START = 'games 1, scans 1, at once 1'

    def test_a_page_without_home_has_the_folders_read(self):
        """Once, and the Home that comes later reads them once itself"""
        self.play('page', 'true true', 'no Home, scans 1, at once 1', 'false 1', 'no Home, scans 1, at once 1', 'games 1, scans 2, at once 1', 'games 1, scans 2, at once 1')

    def test_the_page_s_scan_ends_on_the_home_that_came(self):
        self.play('page home', 'true true', 'games 1, scans 1, at once 1', 'false 1', 'games 1, scans 1, at once 1', 'games 1, scans 1, at once 1', 'games 1, scans 1, at once 1')

    def test_the_page_s_scan_that_fails_can_be_asked_for_again(self):
        self.play('page fails', 'true true', 'no Home, scans 1, at once 1', 'true 0', 'no Home, scans 2, at once 1', 'false 1', 'no Home, scans 2, at once 1', 'games 1, scans 3, at once 1', 'games 1, scans 3, at once 1')

    def test_no_games_folder_nothing_to_list(self):
        self.play('page none', 'false false', 'no Home, scans 0, at once 0', 'false 0', 'no Home, scans 0, at once 0')

    def test_asked_for_while_one_runs(self): self.play('asked', self.START, 'games 2, scans 3, at once 1')

    def test_home_made_again_while_one_runs(self):
        self.play('again', self.START, 'games 2, scans 3, at once 1')
        self.play('again, quiet', self.START, 'games 1, scans 2, at once 1')
        self.play('first', 'games 1, scans 1, at once 1')

    def test_no_home_when_it_ends(self):
        self.play('gone', self.START, 'no Home, scans 2, at once 1', 'games 2, scans 3, at once 1')
        self.play('gone, quiet', self.START, 'no Home, scans 2, at once 1', 'games 1, scans 2, at once 1')

    def test_a_scan_that_fails(self):
        self.play('fails', self.START, 'games 2, scans 3, at once 1')
        self.play('fails, again', self.START, 'games 2, scans 3, at once 1')
        self.play('fails, gone', self.START, 'no Home, scans 2, at once 1', 'games 2, scans 3, at once 1')

    def test_a_failure_after_the_titles(self): self.play('late failure', self.START, 'games 2, scans 4, at once 1')

    def test_a_cleared_build(self):
        self.play('clear', self.START, 'page drawn again', 'games 2, scans 3, at once 1')
        self.play('clear, gone', self.START, 'no Home, scans 2, at once 1', 'page drawn again', 'games 2, scans 3, at once 1')

    def test_access_given(self):
        self.play('access', 'games 0, scans 1, at once 1', 'games 0, scans 1, at once 1', 'games 1, scans 2, at once 1', 'games 1, scans 2, at once 1')

    def test_the_return_reaches_it(self):
        settings = (LIBRARY.parent / 'LibrarySettings.java').read_text(encoding='utf-8')
        self.assertIn('Library.resumed(a);', between(settings, 'public static void resume(Activity a) {', '\n    }\n'))


if __name__ == '__main__':
    unittest.main()
