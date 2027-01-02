"""3DECKER-NX: Check data on a direct NSP/XCI game (dev.peanuts.build.DirectCheck): what it reads, in which order, what each answer of the importer becomes, and when a
kept answer still counts. On the JVM with a made-up importer (skipped without a JDK); the native check itself is dm/peanuts/import/tests/verify_test.c's."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

MAIN = REPO / 'android/app/src/main/java/dev/peanuts'
NATIVE = '''package dev.peanuts.importer;
public final class Native {
    public interface Progress { void on(String step, long done, long total); }
    public static int checkRomfs(String s, Progress p) { return -1; }
    public static void checkRomfsStop(boolean on) { }
    public static String lastError() { return ""; }
    public static int keys(String k) { return -1; }
    public static byte[] readRomfsFile(String s, String r, int n) { return null; }
}
'''
STUBS = '''package dev.peanuts.build;
final class Compressed { static boolean is(java.io.File f) { return false; } }
final class Importer { static String lastError() { return ""; } }
'''
RUN = r'''package dev.peanuts.build;
import java.io.*; import java.nio.file.*; import java.util.*;
public final class Run {
    static void is(Object got, Object want, String what) { if (!String.valueOf(got).equals(String.valueOf(want))) throw new AssertionError(what + ": " + got + ", wanted " + want); }
    static final List<String> read = new ArrayList<>(); static final List<Integer> seen = new ArrayList<>();
    static DirectCheck.Result go(NspDirect.Manifest m, boolean keys, int... rc) {
        read.clear(); seen.clear();
        return DirectCheck.run(m, new DirectCheck.Reader() {
            int i;
            public int check(String s, DirectCheck.Progress p) { read.add(s); p.on(0); p.on(50); p.on(100); return rc[i++]; }
            public String error() { return "Base.nsp is damaged: the bytes at 0x4000 of its RomFS do not match their checksum"; }
            public boolean keys() { return keys; }
        }, seen::add);
    }
    static File file(File d, String n, int size) throws IOException { File f = new File(d, n); Files.write(f.toPath(), new byte[size]); return f; }
    public static void main(String[] a) throws Exception {
        File d = new File(a[0]), b = file(d, "Base.nsp", 600), u = file(d, "Up.nsp", 200), x = file(d, "Dlc.nsp", 200);
        Files.write(new File(d, "nsp-direct.tsv").toPath(), ("format\t1\ntitle_id\t0100AAAA0000B000\nversion\t131072\nbase\t" + b + "\nupdate\t" + u + "\naoc\t1\t0100AAAA0000B001\t" + x
                + "\naoc\t2\t0100AAAA0000B002\t" + new File(d, "gone.nsp") + "\n").getBytes("UTF-8"));
        NspDirect.Manifest m = NspDirect.read(d);
        DirectCheck.Result r = go(m, true, 0, 0);
        is(r.state, DirectCheck.GOOD, "all match"); is(read, Arrays.asList("nsp:" + b + "|" + u, "nsp:" + x + "|aoc/1"), "what is read: as the game opens it, no missing add-on");
        is(seen, "[0, 40, 80, 80, 90, 100]", "one progress over all of it");
        String good = DirectCheck.keep(m, r);
        is(DirectCheck.kept(m, good), DirectCheck.GOOD, "kept"); is(DirectCheck.kept(m, null), DirectCheck.NOT_YET, "never checked"); is(DirectCheck.kept(m, "junk"), DirectCheck.NOT_YET, "junk");
        r = go(m, true, 1, 0);
        is(r.state + " " + r.file + " " + read.size(), DirectCheck.CHANGED + " Base.nsp 1", "stops at the first that does not match, and names it");
        is(DirectCheck.kept(m, DirectCheck.keep(m, r)), DirectCheck.CHANGED, "kept");
        is(go(m, true, 2, 0).state, DirectCheck.NO_SUMS, "a part without checksums"); is(read.size(), 2, "the rest is read"); is(go(m, true, 2, 1).state, DirectCheck.CHANGED, "and can still be bad");
        for (int k : new int[] {3, -1}) { r = go(m, true, k, 0); is(r.state, k, "stopped, or not read"); is(DirectCheck.keep(m, r), null, "nothing is kept of it"); }
        is(go(m, false, 0, 0).state, DirectCheck.UNREAD, "no keys"); is(read.size(), 0, "nothing read");
        // an import that stopped at a file, then the same file played directly: said, until the check finds it good or the file is another
        String why = "Up.nsp: the update v131072 is damaged: the bytes at 0x19ba28000 of its RomFS do not match their checksum"; List<File> in = Arrays.asList(b, u, x);
        is(DirectCheck.altered(why, in), u, "the file the import names");
        is(DirectCheck.altered("Up.nsp is damaged: hash level 2 of its RomFS does not match its checksum", in), u, "another wording of it");
        for (String other : new String[] {null, "", "Up.nsp: the update is damaged: a.nca is 5 bytes, its header says 6", "Gone.nsp: the base game is damaged: the bytes at 0x0 of its RomFS do not match their checksum"})
            is(DirectCheck.altered(other, in), null, "says nothing of a file here: " + other);
        Map<File, String> failed = new HashMap<>();
        is(DirectCheck.words(DirectCheck.known(m, null, failed::get)), "not checked", "nothing known");
        is(DirectCheck.words(DirectCheck.known(m, good, failed::get)), "good", "Check data found it good");
        failed.put(u, DirectCheck.mark(u));
        is(DirectCheck.words(DirectCheck.known(m, null, failed::get)), "altered", "never in silence");
        is(DirectCheck.known(m, good, failed::get), DirectCheck.CHANGED, "an import's bad end after a good check counts");
        file(d, "Up.nsp", 201); is(DirectCheck.known(NspDirect.read(d), null, failed::get), DirectCheck.NOT_YET, "a new copy of it"); is(DirectCheck.kept(NspDirect.read(d), good), DirectCheck.NOT_YET, "another update file: to check again");
        System.out.println("ok");
    }
}
'''


# the real DirectCheckUi over made-up screens: an importer that reads until it is stopped or let go
UI_STUBS = {
    'android/app/Activity': 'package android.app; public class Activity extends android.content.Context { public boolean finishing, destroyed; public boolean isFinishing() { return finishing; } public boolean isDestroyed() { return destroyed; } }',
    'android/content/Context': 'package android.content; public class Context { public Context getApplicationContext() { return new Context(); } }',
    'android/content/DialogInterface': 'package android.content; public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d, int w); } }',
    'android/app/AlertDialog': """package android.app; import android.content.DialogInterface; import java.util.*;
public class AlertDialog implements DialogInterface {
    public static final List<AlertDialog> up = new ArrayList<>();
    public Activity a; public String title, text = ""; public Map<String, DialogInterface.OnClickListener> b = new LinkedHashMap<>();
    public void show() { up.add(this); } public void dismiss() { up.remove(this); }
    public void tap(String n) { DialogInterface.OnClickListener l = b.get(n); dismiss(); if (l != null) l.onClick(this, 0); }
    public static class Builder {
        public final AlertDialog d = new AlertDialog();
        public Builder setMessage(String s) { d.text = s; return this; } public Builder setTitle(String s) { d.title = s; return this; } public Builder setCancelable(boolean c) { return this; }
        public Builder setPositiveButton(String s, DialogInterface.OnClickListener l) { d.b.put(s, l); return this; }
        public Builder setNegativeButton(String s, DialogInterface.OnClickListener l) { d.b.put(s, l); return this; }
        public AlertDialog create() { return d; } public AlertDialog show() { d.show(); return d; }
    }
}""",
    'android/os/Looper': 'package android.os; public class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/Handler': 'package android.os; public class Handler { public static final java.util.concurrent.LinkedBlockingQueue<Runnable> q = new java.util.concurrent.LinkedBlockingQueue<>(); public Handler(Looper l) { } public boolean post(Runnable r) { return q.add(r); } }',
    'android/widget/ProgressBar': 'package android.widget; public class ProgressBar { public int at; public void setMax(int m) { } public void setProgress(int k) { at = k; } }',
    'dev/peanuts/PeanutsPrefs': """package dev.peanuts; import android.content.Context; import java.io.File;
public class PeanutsPrefs { public static String kept; public static String directChecked(Context c, File d) { return kept; } public static void directChecked(Context c, File d, String k) { kept = k; }
    public static String importFailed(Context c, File f) { return null; } public static void importFailed(Context c, File f, String m) { } public static File keysFile(Context c) { return new File(System.getProperty("keys")); } }""",
    'dev/peanuts/build/BuildPipeline': 'package dev.peanuts.build; public class BuildPipeline { public static boolean busy() { return false; } }',
    'dev/peanuts/build/Reimport': 'package dev.peanuts.build; public class Reimport { public static String size(long n) { return n + " B"; } }',
    'dev/peanuts/ui/Sheet': 'package dev.peanuts.ui; import android.app.*; class Sheet extends AlertDialog.Builder { Sheet(Activity a) { d.a = a; } static class Body { Body(Activity a) { } void text(String s) { } void group(android.widget.ProgressBar b) { } } }',
    'dev/peanuts/ui/PUi': """package dev.peanuts.ui; import android.app.*; import android.widget.ProgressBar;
class PUi { static ProgressBar bar; static ProgressBar progress(Activity a) { return bar = new ProgressBar(); } static Sheet sheet(Activity a, String t, Sheet.Body b) { Sheet s = new Sheet(a); s.setTitle(t); return s; }
    static Sheet explain(Activity a, String t, String m, String why) { Sheet s = new Sheet(a); s.setTitle(t); s.setMessage(m); return s; } }""",
    'dev/peanuts/ui/Lang': 'package dev.peanuts.ui; class Lang { static String format(android.content.Context a, String s, Object... o) { return s.replace("{}", String.valueOf(o[0])); } static String any(android.content.Context a, String s) { return s; } }',
    'dev/peanuts/ui/GameSheet': 'package dev.peanuts.ui; class GameSheet { static int drawn; static void closeIfOpen(String t) { drawn++; } }',
    'dev/peanuts/importer/Native': """package dev.peanuts.importer;
public final class Native {
    public interface Progress { void on(String step, long done, long total); }
    public static volatile boolean stop, go; public static volatile int reads;
    public static int checkRomfs(String s, Progress p) { reads++; p.on("", 50, 100); while (!stop && !go) Thread.yield(); return stop ? 3 : 0; }
    public static void checkRomfsStop(boolean on) { stop = on; }
    public static String lastError() { return ""; } public static int keys(String k) { return 0; } public static byte[] readRomfsFile(String s, String r, int n) { return null; }
}""",
}
UI_RUN = r"""package dev.peanuts.ui;
import android.app.*; import android.os.Handler; import dev.peanuts.importer.Native; import java.io.*; import java.nio.file.*; import java.util.concurrent.TimeUnit;
public final class UiRun {
    static void is(Object got, Object want, String what) { if (!String.valueOf(got).equals(String.valueOf(want))) throw new AssertionError(what + ": " + got + ", wanted " + want); }
    static AlertDialog top() { return AlertDialog.up.get(AlertDialog.up.size() - 1); }
    static void main1() throws Exception { Runnable r = Handler.q.poll(20, TimeUnit.SECONDS); if (r == null) throw new AssertionError("the reading went on"); r.run(); }
    static final String T = "0100AAAA0000B000"; static File dir;
    /** Check is tapped, and the reading is at 50 % */
    static Activity begin() throws Exception {
        AlertDialog.up.clear(); Native.go = false; dev.peanuts.PeanutsPrefs.kept = null; GameSheet.drawn = 0; Activity a = new Activity();
        DirectCheckUi.page(a, T); DirectCheckUi.ask(a, dir, T, "Kart"); top().tap("Check"); main1();
        is(top().b.keySet(), "[Stop]", "its sheet"); is(PUi.bar.at, 50, "its progress"); return a;
    }
    /** The reading ended by a stop: nothing more on the screen, nothing kept */
    static void stopped(String what) throws Exception { is(Native.stop, true, what); main1(); is(AlertDialog.up.size() + " " + dev.peanuts.PeanutsPrefs.kept + " " + GameSheet.drawn, "0 null 0", what); }
    public static void main(String[] x) throws Exception {
        dir = new File(x[0]); File b = new File(dir, "Base.nsp"); Files.write(b.toPath(), new byte[600]); System.setProperty("keys", b.getPath());
        Files.write(new File(dir, "nsp-direct.tsv").toPath(), ("format\t1\ntitle_id\t" + T + "\nversion\t0\nbase\t" + b + "\n").getBytes("UTF-8"));
        begin(); top().tap("Stop"); stopped("Stop");
        Activity a = begin(); DirectCheckUi.page(a, null); stopped("Home, or Settings, in the page's place");
        a = begin(); DirectCheckUi.page(a, "0100BBBB0000C000"); stopped("another game's page");
        a = begin(); a.finishing = true; DirectCheckUi.gone(a, false); stopped("the app was left");
        a = begin(); DirectCheckUi.gone(a, true); DirectCheckUi.page(new Activity(), null); stopped("made anew on another page");
        // the same page: turned (the same activity), then folded (another one)
        a = begin(); DirectCheckUi.page(a, T.toLowerCase()); is(Native.stop + " " + AlertDialog.up.size(), "false 1", "a turn changes nothing");
        a.destroyed = true; DirectCheckUi.gone(a, true); is(Native.stop + " " + AlertDialog.up.size(), "false 0", "a fold stops nothing");
        Activity n = new Activity(); DirectCheckUi.page(n, T); is(top().a == n, true, "the sheet is on the new one"); is(top().b.keySet() + " " + PUi.bar.at, "[Stop] 50", "with its Stop and where it was");
        DirectCheckUi.gone(a, false); is(Native.stop, false, "the old activity's end, heard late");
        int reads = Native.reads; Native.go = true; main1(); while (!Handler.q.isEmpty()) main1();
        is(Native.reads, reads, "read once"); is(AlertDialog.up.size(), 1, "one answer"); is(top().a == n, true, "on the new one"); is(top().text, "The data of Kart matches the checksums inside its files.", "the answer");
        is(GameSheet.drawn + " " + dev.peanuts.PeanutsPrefs.kept.charAt(0), "1 0", "kept, and the page drawn");
        // folded, then stopped there
        a = begin(); DirectCheckUi.gone(a, true); DirectCheckUi.page(new Activity(), T); top().tap("Stop"); stopped("Stop after a fold");
        DirectCheckUi.page(a, null); DirectCheckUi.gone(a, false);   // no check runs: nothing
        System.out.println("ok");
    }
}
"""


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DirectCheck(unittest.TestCase):
    def test_answers(self):
        with tempfile.TemporaryDirectory(prefix='dcheck_') as t:
            d = Path(t)
            for n, s in (('Native', NATIVE), ('Compressed', STUBS), ('Run', RUN)):
                (d / (n + '.java')).write_text(s, encoding='utf-8')
            (d / 'game').mkdir()
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'out'), *(str(d / (n + '.java')) for n in ('Native', 'Compressed', 'Run')),
                             str(MAIN / 'build/NspDirect.java'), str(MAIN / 'build/DirectCheck.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'out'), 'dev.peanuts.build.Run', str(d / 'game')], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_the_check_ends_with_its_page(self):
        """Another page, or the app left, stops the reading; a turned or folded phone keeps it, with its Stop"""
        with tempfile.TemporaryDirectory(prefix='dcheckui_') as t:
            d = Path(t)
            srcs = {**UI_STUBS, 'dev/peanuts/build/Stubs': STUBS, 'dev/peanuts/ui/UiRun': UI_RUN}
            for n, s in srcs.items():
                (d / n).parent.mkdir(parents=True, exist_ok=True)
                (d / (n + '.java')).write_text(s, encoding='utf-8')
            (d / 'game').mkdir()
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'out'), *(str(d / (n + '.java')) for n in srcs),
                             *(str(MAIN / p) for p in ('build/NspDirect.java', 'build/DirectCheck.java', 'ui/DirectCheckUi.java'))], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', str(d / 'out'), 'dev.peanuts.ui.UiRun', str(d / 'game')], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)
        m = (MAIN.parent / 'nxnative/android/MainActivity.java').read_text(encoding='utf-8')
        build = m[m.index('    public void build() {'):]
        self.assertIn('DirectCheckUi.page(this, settingsGame == null ? null : settingsGame.titleId);', build[:build.index('\n    }\n')])   # every page is drawn there
        self.assertIn('DirectCheckUi.gone(this, isChangingConfigurations());', m[m.index('protected void onDestroy()'):][:400])

    def test_a_failed_import_is_kept_and_cleared(self):
        """BuildService keeps the failed file and clears it after a good import; the log gets a fixed word only, never a name, on a line of its own"""
        b = (MAIN / 'build/BuildService.java').read_text(encoding='utf-8')
        self.assertIn('if (altered != null) dev.peanuts.PeanutsPrefs.importFailed(this, altered, DirectCheck.mark(altered));', b)
        self.assertIn('for (File f : inputs) dev.peanuts.PeanutsPrefs.importFailed(this, f, null);', b)
        self.assertEqual(b.count('log("import: direct data: " + directData(directDir));'), 2)

    def test_an_import_s_stop_and_a_check_s_are_apart(self):
        jni = (REPO / 'dm/peanuts/import/nximport_jni.c').read_text(encoding='utf-8')
        self.assertIn('Java_dev_peanuts_importer_Native_checkRomfs(JNIEnv *env, jclass cls, jstring spec, jobject cb)', jni)
        self.assertIn('Java_dev_peanuts_importer_Native_checkRomfsStop(JNIEnv *env, jclass cls, jboolean on) { nximport_romfs_check_stop(', jni)


if __name__ == '__main__':
    unittest.main()
