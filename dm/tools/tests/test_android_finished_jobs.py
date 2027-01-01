"""A game prepared while the app is closed is in the list when the app opens (public report: a Switch 2 game missing from All consoles): FinishedJobs of both sides on the JVM with
FinishedJobsJvmTest (its header) and small stand-ins, a second JVM as the packer's process; and that the places it depends on call it. Skipped without a JDK."""
import importlib.util
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
APP, S2 = REPO / 'android/app/src', REPO / 's2/android/app/src'
J = 'java/dev/nxnative/android'
TEST = APP / 'jvmtest' / J / 'FinishedJobsJvmTest.java'

STUBS = {
    'android/app/Application.java': 'package android.app; public class Application { public static String process; public static String getProcessName() { return process; } }',
    'android/os/Process.java': 'package android.os; public final class Process { public static int myPid() { return (int) ProcessHandle.current().pid(); } }',
    'android/util/Log.java': 'package android.util; public final class Log { public static int w(String t, String m) { return 0; } public static int w(String t, String m, Throwable e) { return 0; } public static int e(String t, String m) { System.err.println(m); return 0; } }',
    'android/content/Intent.java': 'package android.content; public class Intent { public Intent(Context c, Class<?> k) { } }',
    'android/content/BroadcastReceiver.java': 'package android.content; public abstract class BroadcastReceiver { public static class PendingResult { public void finish() { } } public final PendingResult goAsync() { return null; } public abstract void onReceive(Context c, Intent i); }',
    'android/content/Context.java': '''package android.content;
import java.io.File;
public class Context {
    public static int sent; private final File root;
    public Context(File root) { this.root = root; }
    public File getFilesDir() { return new File(root, "files"); }
    public String getPackageName() { return "app"; }
    public Context getApplicationContext() { return this; }
    public void sendBroadcast(Intent i) { sent++; }
}''',
    'android/content/SharedPreferences.java': '''package android.content;
public class SharedPreferences {
    private static final java.util.Map<String, String> M = new java.util.HashMap<>();
    public String getString(String k, String none) { return M.getOrDefault(k, none); }
    public Editor edit() { return new Editor(); }
    public static class Editor {
        public Editor putString(String k, String v) { M.put(k, v); return this; }
        public Editor remove(String k) { M.remove(k); return this; }
        public void apply() { }
    }
}''',
    'dev/nxnative/android/Prefs.java': 'package dev.nxnative.android; final class Prefs { static android.content.SharedPreferences open(android.content.Context c, String n) { return new android.content.SharedPreferences(); } }',
    'dev/nxnative/android/Folders.java': 'package dev.nxnative.android; final class Folders { static String pickedPack(android.content.Context c, String id) { return null; } static void pickedPack(android.content.Context c, String id, String p) { } }',
    'dev/nxnative/android/AppStorage.java': 'package dev.nxnative.android; final class AppStorage { static java.io.File pack(android.content.Context c, String id) { return new java.io.File("/packs/" + id); } }',
    'dev/nxnative/android/Ondevice.java': 'package dev.nxnative.android; final class Ondevice { static boolean watching() { return false; } }',
    'dev/nxnative/android/ImportOverJob.java': 'package dev.nxnative.android; final class ImportOverJob { static boolean working() { return false; } }',
    'dev/nxnative/android/BuildConfig.java': 'package dev.nxnative.android; final class BuildConfig { static final String NX_PACK_ENGINE = "python"; }',
    'dev/nxnative/android/GameList.java': 'package dev.nxnative.android; final class GameList { static boolean samePath(String a, String b) { return a.equals(b); } }',
    'dev/nxnative/android/Pack.java': '''package dev.nxnative.android;
final class Pack {
    static boolean missing; boolean simulated; String name = "", titleId;
    static Pack read(java.io.File f) throws java.io.IOException { if (missing) throw new java.io.IOException("no pack"); Pack p = new Pack(); p.titleId = f.getName(); return p; }
    static String libraryProblem(java.io.File f, String id) { return null; }
    String unfinishedModule() { return null; }
    static java.util.List<String> nupMembers(java.io.File f) { return java.util.List.of(); }
}''',
    # the list: one file written whole, as the preferences are
    'dev/nxnative/android/Game.java': '''package dev.nxnative.android;
import android.content.Context;
import java.io.*; import java.nio.file.*; import java.util.*;
final class Game {
    final String titleId, name, gameDir, packDir;
    Game(String t, String n, String g, String p) { titleId = t; name = n; gameDir = g; packDir = p; }
    private static Path file(Context c) { return new File(c.getFilesDir(), "games").toPath(); }
    static List<Game> load(Context c) {
        List<Game> out = new ArrayList<>();
        try { if (Files.exists(file(c))) for (String l : Files.readAllLines(file(c))) { String[] x = l.split("\\t"); out.add(new Game(x[0], x[1], x[2], x[3])); } } catch (IOException e) { throw new UncheckedIOException(e); }
        return out;
    }
    static void save(Context c, List<Game> l) {
        StringBuilder b = new StringBuilder(); for (Game g : l) b.append(g.titleId + "\\t" + g.name + "\\t" + g.gameDir + "\\t" + g.packDir + "\\n");
        try { Files.createDirectories(file(c).getParent()); Files.write(file(c), b.toString().getBytes("UTF-8")); } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    static Game put(Context c, Game g) { List<Game> l = load(c); l.removeIf(x -> x.gameDir.equals(g.gameDir)); l.add(g); save(c, l); return g; }
}''',
    'dev/nxnative/android/Job.java': '''package dev.nxnative.android;
import java.io.*; import java.nio.file.*;
final class Job {
    static File last; final File file; private final String[] s;
    private Job(File f, String[] s) { file = f; this.s = s; }
    static Job read(File f) throws IOException { return new Job(f, Files.readString(f.toPath()).split("\\n")); }
    static File remembered(android.content.Context c) { return last; } static void remember(android.content.Context c, File f) { last = f; }
    String name() { return s[0]; } String state() { return s[1]; } long created() { return Long.parseLong(s[2]); } int program() { return Integer.parseInt(s[3]); }
    String titleId() { return String.format("01%012X%02X", s[0].hashCode() & 0xffffffffL, program()); }
    File dump() { return new File("/dump/" + s[0]); } File pack() { return new File("/packs/" + titleId()); }
    boolean apkChanged() { return false; } String modArgs() { return s[0].equals("mod") ? "x" : ""; } String buildKey() { return null; }
    boolean gpuPhase() { return s[1].equals("gpu"); } boolean publishedPack() { return !Pack.missing; }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Finished(unittest.TestCase):
    def side(self, name, src):
        with tempfile.TemporaryDirectory(prefix='finished_', ignore_cleanup_errors=True) as t:
            tmp = Path(t); stubs = []
            for f, text in STUBS.items():
                p = tmp / 'stub' / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8'); stubs.append(str(p))
            r = javarun.run(['javac', '-d', str(tmp / 'classes'), str(src / 'ondevice' / J / 'FinishedJobs.java'), str(TEST), *stubs], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(tmp / 'classes'), 'dev.nxnative.android.FinishedJobsJvmTest', str(tmp / 'run'), name], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'(?m)^ok \d+')

    def test_switch_1(self): self.side('s1', APP)
    def test_switch_2(self): self.side('s2', S2)


class Places(unittest.TestCase):
    def read(self, p): return p.read_text(encoding='utf-8')

    def test_every_end_leaves_a_receipt(self):
        """finished() records before anything that returns early (the next job, the next program)"""
        for src, sig in ((APP, 'private void finished(Thread w) {'), (S2, 'private void finished() {')):
            body = self.read(src / 'ondevice' / J / 'PackService.java').split(sig)[1].split('\n    }\n')[0]
            at = body.index('FinishedJobs.record(this, j);')
            for later in ('nextProgram(', 'startWaitingBuild(', 'startNext(', 'stopSelf('):
                if later in body: self.assertLess(at, body.index(later), later)

    def test_only_the_launcher_writes_the_list(self):
        """The list is written whole: no class of the packer's or the game's process may write it"""
        for src in (APP, S2):
            for f in ('ondevice/%s/PackService.java', 'ondevice/%s/Job.java', 'main/%s/GameActivity.java'):
                self.assertNotRegex(self.read(src / (f % J)), r'\bGame\.(put|save|touch|remove|rename|collapse)\(|FinishedJobs\.(add|mark|collect)\(', f)

    def test_removing_a_game_forgets_its_finished_job(self):
        """Every way a player's removal goes, and the card: the panel draws none for a job that is over"""
        for src, n in ((APP, 1), (S2, 2)):
            text = self.read(src / 'main' / J / 'MainActivity.java')
            self.assertEqual(len(re.findall(r'\bGame\.remove\(this, [^\n]*\n\s*FinishedJobs\.removed\(this, g\.gameDir\);', text)), n)
            self.assertEqual(text.count('Game.remove('), n)
            self.assertIn('|| FinishedJobs.over(a, job)) { keepScreen(false); view.setVisibility(View.GONE);', self.read(src / 'ondevice' / J / 'Ondevice.java'))
        self.assertIn('FinishedJobs.removed(a, g.gameDir);', self.read(S2 / 'main' / J / 'GameDelete.java'))
        self.assertIn('FinishedJobs.removed(act, gameDir);', self.read(APP / 'main/java/dev/peanuts/ui/Library.java'))

    def test_read_where_the_list_is(self):
        m = APP / 'main' / J
        scan = self.read(m / 'AllGamesActivity.java').split('private void scan() {')[1]
        self.assertLess(scan.index('S2.finished(c);'), scan.index('s2Games(c)'))
        front = self.read(m / 'HomeFront.java').split('static void read(MainActivity a) {')[1]
        self.assertLess(front.index('S2.finished(c);'), front.index('s2Games(c)'))
        self.assertIn('FinishedJobs.collect(this); S2.finished(this);', self.read(m / 'NxApp.java'))
        self.assertIn('"dev.nxnative.android.s2.FinishedJobs").getMethod("collect"', self.read(m / 'S2.java'))

    def test_the_receiver_runs_in_the_launchers_process(self):
        row = '<receiver android:name=".FinishedJobs$Ended" android:exported="false" />'
        for src in (APP, S2): self.assertIn(row, self.read(src / 'ondevice/AndroidManifest.xml'))
        spec = importlib.util.spec_from_file_location('import_s2', REPO / 'android/s2lib/import_s2.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        made = mod.manifest(S2 / 'main/AndroidManifest.xml', S2 / 'ondevice/AndroidManifest.xml', {})
        self.assertRegex(made, r'<receiver android:name="dev\.nxnative\.android\.s2\.FinishedJobs\$Ended" android:exported="false" />')


if __name__ == '__main__':
    unittest.main()
