"""Add game, Copy into the app: how a copy ended is told once, on the launcher's screen that shows then. Android makes that screen again while a copy runs (dark mode, a fold,
a controller): the old one is gone, and its word on the copy, and the game's place in the list, went with it. The whole GameCopy.java and CopyPlan.java of each app over
stand-ins for Android; that MainActivity.onResume tells GameCopy is read in the source. Skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

APPS = {'switch 1': REPO / 'android/app/src/main/java/dev/nxnative/android', 'switch 2': REPO / 's2/android/app/src/main/java/dev/nxnative/android'}
P = 'dev/nxnative/android/'

STANDINS = {
    'android/content/Context': 'public class Context { public static java.io.File files; public ContentResolver getContentResolver() { return new ContentResolver(); } }',
    'android/content/Intent': '''public class Intent {
    public static final String ACTION_OPEN_DOCUMENT_TREE = "tree"; public static final int FLAG_GRANT_READ_URI_PERMISSION = 1, FLAG_GRANT_PERSISTABLE_URI_PERMISSION = 64;
    private final String data; public Intent(String s) { data = s; } public Intent addFlags(int f) { return this; } public Intent putExtra(String k, Object v) { return this; }
    public android.net.Uri getData() { return new android.net.Uri(data); } }''',
    'android/content/SharedPreferences': '''public class SharedPreferences { public SharedPreferences edit() { return this; } public SharedPreferences putString(String k, String v) { return this; }
    public boolean commit() { return true; } }''',
    'android/net/Uri': 'public class Uri { private final String s; public Uri(String s) { this.s = s; } @Override public String toString() { return s; } }',
    'android/provider/OpenableColumns': 'public interface OpenableColumns { String DISPLAY_NAME = "name", SIZE = "size"; }',
    'android/provider/DocumentsContract': '''public class DocumentsContract { public static final String EXTRA_INITIAL_URI = "at";
    public static class Document { public static final String COLUMN_DOCUMENT_ID = "id", COLUMN_DISPLAY_NAME = "name", COLUMN_MIME_TYPE = "mime", COLUMN_SIZE = "size", MIME_TYPE_DIR = "dir"; }
    public static String getTreeDocumentId(android.net.Uri u) { return u.toString(); }
    public static android.net.Uri buildDocumentUriUsingTree(android.net.Uri t, String id) { return new android.net.Uri(id); }
    public static android.net.Uri buildChildDocumentsUriUsingTree(android.net.Uri t, String id) { return new android.net.Uri("children:" + id); } }''',
    'android/database/Cursor': '''public class Cursor implements AutoCloseable {
    private final java.io.File[] rows; private final String[] cols; private int at = -1; public Cursor(java.io.File[] r, String[] c) { rows = r; cols = c; }
    public boolean moveToNext() { return ++at < rows.length; } public boolean moveToFirst() { at = 0; return rows.length > 0; } public boolean isNull(int c) { return false; }
    public String getString(int c) { java.io.File f = rows[at]; return cols[c].equals("id") ? f.getPath() : cols[c].equals("name") ? f.getName() : f.isDirectory() ? "dir" : "file"; }
    public long getLong(int c) { return rows[at].length(); } @Override public void close() {} }''',
    # The provider: a folder of this computer. The copy stops in front of the file "last" until the test lets it go on; broken: that file cannot be read
    'android/content/ContentResolver': '''public class ContentResolver {
    public static final java.util.concurrent.CountDownLatch inside = new java.util.concurrent.CountDownLatch(1), goOn = new java.util.concurrent.CountDownLatch(1); public static volatile boolean broken;
    public void takePersistableUriPermission(android.net.Uri u, int f) {}
    public android.database.Cursor query(android.net.Uri u, String[] cols, String a, String[] b, String c) {
        String s = u.toString(); if (!s.startsWith("children:")) return new android.database.Cursor(new java.io.File[] {new java.io.File(s)}, cols);
        java.io.File[] k = new java.io.File(s.substring(9)).listFiles(); java.util.Arrays.sort(k); return new android.database.Cursor(k, cols); }
    public java.io.InputStream openInputStream(android.net.Uri u) throws java.io.IOException {
        if (u.toString().endsWith("last")) { inside.countDown(); try { goOn.await(); } catch (InterruptedException e) { throw new java.io.IOException(e); } if (broken) throw new java.io.IOException("the card was taken out"); }
        return new java.io.FileInputStream(u.toString()); } }''',
    'android/content/DialogInterface': 'public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d, int which); } }',
    'android/view/WindowManager': 'public class WindowManager { public static class LayoutParams { public static final int FLAG_KEEP_SCREEN_ON = 128; } }',
    'android/view/Window': 'public class Window { public void addFlags(int f) {} public void clearFlags(int f) {} }',
    'android/widget/TextView': 'public class TextView { public void setTextSize(float s) {} public void setText(CharSequence s) {} }',
    # As Android: a window closed after its destroyed activity took it away throws
    'android/app/AlertDialog': '''public class AlertDialog implements android.content.DialogInterface { private final Activity owner; public AlertDialog(Activity a) { owner = a; }
    public void dismiss() { if (owner.isDestroyed()) throw new IllegalArgumentException("View not attached to window manager"); } }''',
    'android/app/Activity': '''public class Activity extends android.content.Context { private static Thread main;
    public static final java.util.concurrent.ExecutorService MAIN = java.util.concurrent.Executors.newSingleThreadExecutor(r -> { main = new Thread(r, "main"); main.setDaemon(true); return main; });
    public boolean finishing, destroyed; public boolean isFinishing() { return finishing; } public boolean isDestroyed() { return destroyed; }
    public android.view.Window getWindow() { return new android.view.Window(); } public void startActivityForResult(android.content.Intent i, int r) {}
    public final void runOnUiThread(Runnable r) { MAIN.execute(() -> { try { r.run(); } catch (Throwable t) { t.printStackTrace(); System.exit(3); } }); } }''',
    P + 'Around': '''class AppStorage { static java.io.File root(android.content.Context c) { return android.content.Context.files; } }
class Prefs { static android.content.SharedPreferences of(android.content.Context c) { return new android.content.SharedPreferences(); } }
class Nup { static String extOf(String n) { throw new AssertionError("only for a picked file"); } }
class PickedPath { static boolean importArchive(String n) { return false; } }
class NxPlayback { static boolean only(android.content.Context c, String id, java.io.File f) { return false; } }
class GameList { static String canon(String p) { return p; } }
class Game { String titleId, gameDir; static java.util.List<Game> load(android.content.Context c) { return new java.util.ArrayList<>(); } }
class SteadyFile extends java.io.FileOutputStream { SteadyFile(java.io.File f) throws java.io.IOException { super(f); } }
class Sheet { final android.app.Activity a; Sheet(android.app.Activity a) { this.a = a; } Sheet setNegativeButton(CharSequence s, android.content.DialogInterface.OnClickListener l) { return this; }
    Sheet setCancelable(boolean on) { return this; } android.app.AlertDialog show() { return new android.app.AlertDialog(a); } }
class Ui { static android.widget.TextView small(android.app.Activity a, CharSequence s) { return new android.widget.TextView(); } static Sheet sheet(android.app.Activity a, CharSequence s, android.widget.TextView t) { return new Sheet(a); } }''',
    P + 'Tx': '''class Tx { static String s(int id, Object... x) { StringBuilder b = new StringBuilder("text"); for (Object o : x) b.append(' ').append(o); return b.toString(); } }''',
    P + 'MainActivity': '''public class MainActivity extends android.app.Activity { private static int made; private final int number = ++made;
    void copied(java.io.File g) { System.out.println("screen " + number + (destroyed ? " (gone)" : "") + " adds " + g.getName()); }
    void error(String s) { System.out.println("screen " + number + (destroyed ? " (gone)" : "") + " says " + (s.contains("the card was taken out") ? "why" : s)); } }''',
    P + 'Run': '''public class Run {
    static MainActivity at; static void main(Runnable r) throws Exception { android.app.Activity.MAIN.submit(r).get(); }
    static void open() { if (at != null) at.destroyed = true; at = new MainActivity(); GameCopy.resume(at); }
    public static void main(String[] a) throws Exception {
        android.content.Context.files = new java.io.File(a[2]); android.content.ContentResolver.broken = a[0].contains("broken");
        main(Run::open); main(() -> GameCopy.activityResult(at, GameCopy.PICK_TREE, new android.content.Intent(a[1])));
        android.content.ContentResolver.inside.await();
        if (a[0].contains("again")) main(Run::open);
        if (a[0].contains("closed")) at.finishing = true;   // the player leaves the launcher
        android.content.ContentResolver.goOn.countDown();
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("game-copy")) t.join();
        main(() -> {}); System.out.println("copied");
        if (a[0].contains("closed")) main(Run::open);
        main(() -> GameCopy.resume(at));   // back from another screen: nothing is told a second time
    } }''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CopyEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='copyend_')
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        if shutil.disk_usage(cls.dir).free < 3 << 30:
            raise unittest.SkipTest('less than 3 GiB free: the copy itself asks for 2')
        (cls.dir / 'Kart Game/romfs').mkdir(parents=True)
        for name in ('main', 'romfs/last'):
            (cls.dir / 'Kart Game' / name).write_bytes(b'data' * 100)
        for app, src in APPS.items():
            own = {f'{P}{n}': (src / f'{n}.java').read_text(encoding='utf-8') for n in ('GameCopy', 'CopyPlan')}
            texts = sorted(set(re.findall(r'R\.string\.(\w+)', own[P + 'GameCopy'])))
            files = {k: f'package {k.rpartition("/")[0].replace("/", ".")};\n{v}' for k, v in STANDINS.items()} | own
            files[P + 'R'] = 'package dev.nxnative.android; class R { static class string { static final int none = 0' + ''.join(f', {t} = 1' for t in texts) + '; } }'
            for name, text in files.items():
                f = cls.dir / app / f'{name}.java'
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding='utf-8')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(cls.dir / app / 'out'), *map(str, (cls.dir / app).rglob('*.java'))], capture_output=True, text=True)
            assert r.returncode == 0, app + r.stderr

    def told(self, case, *want):
        for app in APPS:
            with self.subTest(app=app), tempfile.TemporaryDirectory(dir=self.dir) as files:
                r = javarun.run(['java', '-cp', str(self.dir / app / 'out'), 'dev.nxnative.android.Run', case, str(self.dir / 'Kart Game'), files], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(r.stdout.splitlines(), list(want))
                self.assertEqual([p.name for p in Path(files).rglob('Kart Game*')], [] if 'broken' in case else ['Kart Game'])

    def test_the_screen_stays(self):
        self.told('stays', 'screen 1 adds Kart Game', 'copied')
        self.told('stays, broken', 'screen 1 says why', 'copied')

    def test_the_screen_is_made_again(self):
        self.told('again', 'screen 2 adds Kart Game', 'copied')
        self.told('again, broken', 'screen 2 says why', 'copied')

    def test_no_screen_until_the_app_is_opened_again(self): self.told('again, closed', 'copied', 'screen 3 adds Kart Game')

    def test_a_return_reaches_it(self):
        for app, src in APPS.items():
            main = (src / 'MainActivity.java').read_text(encoding='utf-8')
            at = main.index('protected void onResume() {')
            self.assertIn('        GameCopy.resume(this);', main[at:main.index('\n    }\n', at)], app)


if __name__ == '__main__':
    unittest.main()
