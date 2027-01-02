"""3DECKER-NX: the update's state (dev.peanuts.update.Updates) run on the JVM with its real download, small update and a release in a folder (TestRelease); Android's few classes are
stand-ins, and the main thread is a queue the test empties when it wants, so that a tap comes exactly between a job's end and its word. Skipped without a JDK."""
import shutil
import sys as _sys
import tempfile
import unittest
from pathlib import Path
_sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402

APP = Path(__file__).resolve().parents[2] / 'android/app/src'
UPDATE = APP / 'main/java/dev/peanuts/update'
REAL = ('Updates', 'Problem', 'ApkDownload', 'Patch', 'SmallUpdate', 'PieceList', 'Offer', 'HttpWeb', 'TestRelease')

STANDINS = {
    'android.app.Activity': '''public class Activity extends android.content.Context { public boolean isFinishing(){return false;} public boolean isDestroyed(){return false;}
      public Application getApplication(){return new Application();} public void startActivity(android.content.Intent i){} }''',
    'android.app.Application': '''public class Application { public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){} public interface ActivityLifecycleCallbacks {
      void onActivityResumed(Activity a); void onActivityPaused(Activity a); void onActivityCreated(Activity a, android.os.Bundle b); void onActivityStarted(Activity a); void onActivityStopped(Activity a);
      void onActivitySaveInstanceState(Activity a, android.os.Bundle b); void onActivityDestroyed(Activity a); } }''',
    'android.content.Context': '''public class Context { public static final int MODE_PRIVATE=0; public static java.io.File root; public static String apk; static SharedPreferences p=new SharedPreferences();
      public Context getApplicationContext(){return this;} public java.io.File getCacheDir(){return new java.io.File(root,"cache");} public java.io.File getFilesDir(){return new java.io.File(root,"files");}
      public SharedPreferences getSharedPreferences(String n,int m){return p;} public String getPackageName(){return "x";} public <T> T getSystemService(Class<T> k){return null;}
      public android.content.pm.ApplicationInfo getApplicationInfo(){ android.content.pm.ApplicationInfo i=new android.content.pm.ApplicationInfo(); i.sourceDir=apk; return i; }
      public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();} public Assets getAssets(){return new Assets();}
      public static class Assets { public java.io.InputStream open(String n) throws java.io.IOException { throw new java.io.IOException(n); } } }''',
    'android.content.pm.ApplicationInfo': 'public class ApplicationInfo { public String sourceDir; public String[] splitSourceDirs, splitNames; }',
    'android.content.pm.PackageManager': 'public class PackageManager { public boolean canRequestPackageInstalls(){return true;} }',
    'android.content.SharedPreferences': '''public class SharedPreferences { java.util.Map<String,String> m=new java.util.concurrent.ConcurrentHashMap<>(); public String getString(String k,String d){return m.getOrDefault(k,d==null?"":d).isEmpty()?d:m.get(k);}
      public Editor edit(){return new Editor();} public class Editor { public Editor putString(String k,String v){m.put(k,v);return this;} public Editor remove(String k){m.remove(k);return this;} public void apply(){} } }''',
    'android.content.Intent': 'public class Intent { public static final String ACTION_VIEW="v"; public Intent(String a){} public Intent(String a,android.net.Uri u){} }',
    'android.net.Uri': 'public class Uri { public static Uri parse(String s){return null;} public static String encode(String s){return s;} }',
    'android.net.ConnectivityManager': 'public class ConnectivityManager { public Object getActiveNetwork(){return this;} public boolean isActiveNetworkMetered(){return false;} }',
    'android.graphics.Bitmap': 'public class Bitmap {}',
    'android.os.Bundle': 'public class Bundle {}',
    'android.os.Looper': 'public class Looper { public static Looper getMainLooper(){return null;} }',
    'android.os.Handler': '''public class Handler { public static final java.util.concurrent.LinkedBlockingQueue<Runnable> Q=new java.util.concurrent.LinkedBlockingQueue<>(); public Handler(Looper l){} public boolean post(Runnable r){return Q.add(r);} }''',
    'android.os.SystemClock': 'public class SystemClock { public static long elapsedRealtime(){return System.nanoTime()/1000000;} }',
    'android.provider.Settings': 'public class Settings { public static final String ACTION_MANAGE_UNKNOWN_APP_SOURCES="a",ACTION_INTERNAL_STORAGE_SETTINGS="b"; }',
    'android.util.Log': 'public class Log { public static int i(String t,String m){return 0;} public static int w(String t,String m){return 0;} }',
    'android.widget.Toast': 'public class Toast { public static final int LENGTH_LONG=1; public static Toast makeText(android.content.Context c,String s,int l){return new Toast();} public void show(){} }',
    'dev.nxnative.android.BuildConfig': 'public final class BuildConfig { public static final String VERSION_NAME="2.1.7",APPLICATION_ID="x.test"; public static final boolean NX_RELEASE=false; }',
    'dev.peanuts.SafePrefs': 'public final class SafePrefs { public static android.content.SharedPreferences open(android.content.Context c, String n) { return c.getSharedPreferences(n, 0); } }',
    'dev.nxnative.android.UpdateSavesUi': 'public class UpdateSavesUi { public static int copies; public static void beforeInstall(android.app.Activity a,String v,Runnable r){ copies++; r.run(); } }',
    'dev.peanuts.PeanutsPrefs': 'public class PeanutsPrefs { public static boolean betaUpdates(Object c){return false;} }',
    'dev.peanuts.build.ReuseCheck': 'public class ReuseCheck { public static boolean gameRunning(Object c){return false;} }',
    'dev.peanuts.update.Install': '''final class Install { static int commits; static boolean pieces; static Told told; static void whole(Object c) throws Problem { if (pieces) throw new Problem(Problem.Why.PIECES, "psp"); } interface Told { void ask(android.content.Intent i); void done(); void failed(Problem p); } static void free(Object c) throws Problem {} static void abandon(Object c){}
      static void check(Object c, java.io.File f) throws Problem {} static void commit(Object c, java.io.File f, String s, Told t) throws Problem { commits++; told=t; }
      static final class Part { final String name; Part(String n){name=n;} } static String last; static void commit(Object c, boolean full, java.util.List<Part> l, java.util.List<String> gone, Told t) throws Problem { last=full+""; for (Part p : l) last+=" "+p.name; commits++; } }''',
    'dev.peanuts.update.PieceStore': '''final class PieceStore { static java.util.TreeSet<String> have; static boolean inPieces(Object c){return have!=null;} static java.util.TreeSet<String> pieces(Object c){return new java.util.TreeSet<>(have);}
      static java.util.List<PieceList.Item> items(Object c, java.util.Collection<String> k, Offer o, java.io.File root, boolean small) throws java.io.IOException { java.io.File f=new java.io.File(android.content.Context.apk); return PieceList.items(k,o.pieces,java.util.Map.of(ApkDownload.sha(f,f.length(),null,()->false),f),root,small); }
      static void clear(java.io.File root){ java.io.File[] l=root.listFiles(); if (l!=null) for (java.io.File d : l) { ApkDownload.clear(d); d.delete(); } }
      static java.util.List<Install.Part> parts(Object c, java.util.List<PieceList.Item> l) throws Problem { java.util.List<Install.Part> o=new java.util.ArrayList<>(); for (PieceList.Item i : l) { if (!i.here()) throw new Problem(Problem.Why.MISMATCH, i.key); o.add(new Install.Part(i.apk())); } return o; } }''',
}

TEST = r'''package dev.peanuts.update;
import java.io.File; import java.nio.file.*; import java.util.*; import java.util.concurrent.*;
import android.os.Handler; import android.app.Activity; import dev.peanuts.update.Updates.Phase;
public class StatesTest {
  static int bad; static File rel; static Offer good, damaged; static Activity a = new Activity();
  static void is(String what, Object have, Object want) { if (!Objects.equals(have, want)) { bad++; System.out.println("FAIL " + what + ": " + have + " instead of " + want); } }
  /** the worker has done all it was given; its words wait in the queue */
  static void worked() throws Exception { var f = Updates.class.getDeclaredField("WORK"); f.setAccessible(true); ((ExecutorService) f.get(null)).submit(() -> { }).get(30, TimeUnit.SECONDS); }
  static void told() { for (Runnable r; (r = Handler.Q.poll()) != null; ) r.run(); }
  static void settle() throws Exception { worked(); told(); worked(); told(); }
  static String sha(File f) throws Exception { return ApkDownload.sha(f, f.length(), null, () -> false); }
  static ApkDownload.Want want(String tag, String file, String name) throws Exception { File f = new File(rel, file); return new ApkDownload.Want(tag, name, "https://github.com/x/" + file, f.length(), sha(f)); }
  static Offer offer(String tag, String patch) throws Exception {
    File n = new File(rel, "new.zip"); String from = sha(new File(android.content.Context.apk)).substring(0, 16);
    return new Offer(tag, tag.substring(1), "", "3decker-nx.apk", "https://github.com/x/new.zip", n.length(), sha(n), "GitHub", null, false, u -> u.startsWith("https://github.com/x/"), List.of(want(tag, patch, "update-2.1.7-to-" + tag.substring(1) + "-" + from + ".patch")));
  }
  static void found(Offer o) throws Exception {
    Updates.check(a, new Updates.Source() { public Offer newest() { return o; } public Offer own() { return null; } public boolean beta() { return false; } public String notes() { return null; } public void picture(android.content.Context c, String u, int m, java.util.function.Consumer<android.graphics.Bitmap> g) { } });
    for (long t = System.currentTimeMillis(); Updates.phase() == Phase.CHECKING && System.currentTimeMillis() - t < 30000; ) { Runnable r = Handler.Q.poll(1, TimeUnit.SECONDS); if (r != null) r.run(); }
  }
  static void whole(String what, Offer o) { is(what + ": said", Updates.phase() + " " + (Updates.problem() == null ? null : Updates.problem().why), "FAILED PATCH"); is(what + ": small", Updates.small(), false); is(what + ": size", Updates.size(), o.apk.size); is(what + ": total", Updates.total(), o.apk.size); is(what + ": says", Updates.says(), Updates.Says.WHOLE); }

  public static void main(String[] x) throws Exception {
    rel = new File(x[0]); android.content.Context.root = new File(x[1]); android.content.Context.apk = x[2];
    TestRelease.list(Map.of("dir", x[0]));
    // a finished download that is deleted: the next one is small again
    Offer o = offer("v2.1.8", "good.patch"); long small = o.patches.get(0).size;
    found(o); is("found", Updates.phase() + " " + Updates.size(), "FOUND " + small);
    is("says small", Updates.says(), Updates.Says.SMALL); Updates.download(a, false); is("says small while it comes", Updates.phase() + " " + Updates.says(), "RUNNING SMALL"); settle(); is("ready", Updates.phase() + " " + Updates.small() + " " + Updates.says(), "READY false HERE");
    Updates.discard(a); settle(); is("deleted", Updates.phase() + " " + Updates.small() + " " + Updates.size() + " " + Updates.total() + " " + Updates.done(), "FOUND true " + small + " " + small + " 0"); is("deleted says", Updates.says(), Updates.Says.SMALL);
    Updates.download(a, false); settle(); is("ready again", Updates.phase(), Phase.READY); is("the APK", sha(ApkDownload.apk(new File(a.getCacheDir(), "app-update"))), o.apk.sha256);
    // the same after a new start of the app, which finds the whole APK there
    found(o); is("found whole", Updates.phase() + " " + Updates.says(), "READY HERE"); Updates.discard(a); settle(); is("deleted after a start", Updates.phase() + " " + Updates.small(), "FOUND true");
    // deleted, and Update tapped before the worker answers: what was said is downloaded, and its answer changes nothing
    Updates.download(a, false); settle(); Updates.discard(a); long said = Updates.size(); Updates.download(a, false); settle(); is("at once", Updates.phase() + " " + said, "READY " + o.apk.size); Updates.discard(a); settle();

    // paused just as the small update fails: said at once, with the whole size, and nothing is downloaded by itself
    Offer p = offer("v2.1.9", "damaged.patch"); found(p); is("found 2", Updates.small(), true);
    Updates.download(a, false); worked(); Updates.pause(); is("paused", Updates.phase(), Phase.PAUSED); told(); whole("paused as it failed", p);
    found(p); is("not small again", Updates.phase() + " " + Updates.small() + " " + Updates.says(), "FOUND false WHOLE");
    // paused and on again before the word came: no second download of it
    Offer q = offer("v2.1.10", "damaged.patch"); found(q);
    Updates.download(a, false); worked(); Updates.pause(); new File(rel, "damaged.patch").delete(); Updates.download(a, false); worked(); told(); whole("on again", q); is("why", Updates.problem().detail, "it did not work before");
    // deleted as it failed: the whole size is what the page says
    Files.copy(new File(rel, "damaged2.patch").toPath(), new File(rel, "damaged.patch").toPath());
    Offer r = offer("v2.1.11", "damaged.patch"); found(r); Updates.download(a, false); worked(); Updates.discard(a); settle(); is("deleted as it failed", Updates.phase() + " " + Updates.small() + " " + Updates.size(), "FOUND false " + r.apk.size);
    is("whole offered", Updates.says(), Updates.Says.WHOLE); Updates.download(a, false); is("whole comes", Updates.phase() + " " + Updates.says(), "RUNNING WHOLE"); settle(); is("the whole one", Updates.phase() + " " + Updates.says(), "READY HERE");
    is("nothing installed by itself", Install.commits, 0);
    // an app in pieces: nothing of the one APK is downloaded, nor are the saves copied for one that is here already
    Install.pieces = true; int copies = dev.nxnative.android.UpdateSavesUi.copies;
    Updates.install(a); settle(); is("pieces, downloaded before", Updates.phase() + " " + Updates.problem().why + " " + Updates.failedIn(), "FAILED PIECES INSTALLING");
    is("no copy, no install", dev.nxnative.android.UpdateSavesUi.copies + " " + Install.commits, copies + " 0");
    Updates.discard(a); settle(); Updates.download(a, false); settle(); is("pieces", Updates.phase() + " " + Updates.problem().why + " " + Updates.done(), "FAILED PIECES 0");
    for (String d : new String[] {"app-update", "app-update-small"}) { String[] l = new File(a.getCacheDir(), d).list(); is("nothing in " + d, l == null ? 0 : l.length, 0); }
    // the same app and a release with its pieces: each comes as it can, and all of them go in together, with the consoles the app has and no other
    PieceStore.have = new TreeSet<>(List.of("psp")); String from = sha(new File(x[2])).substring(0, 16);
    Offer s = offer("v2.1.12", "good.patch"); s.pieces = List.of(want("v2.1.12", "base.split", "3decker-nx-2.1.12-base.split"), want("v2.1.12", "new.zip", "3decker-nx-2.1.12-piece-psp.split"), want("v2.1.12", "base.split", "3decker-nx-2.1.12-piece-gc.split"),
        want("v2.1.12", "good.patch", "update-piece-psp-2.1.7-to-2.1.12-" + from + ".patch"));
    long base = new File(rel, "base.split").length(); found(s); is("pieces found", Updates.phase() + " " + Updates.size() + " " + Updates.consoles(), "FOUND " + (small + base) + " [psp]"); is("pieces say", Updates.says(), Updates.Says.PIECES);
    int before = dev.nxnative.android.UpdateSavesUi.copies;
    Updates.download(a, false); settle(); is("pieces ready", Updates.phase() + " " + Updates.done(), "READY " + (small + base));
    Updates.discard(a); settle(); is("pieces deleted", Updates.phase() + " " + Updates.done(), "FOUND 0");
    Updates.download(a, false); settle(); found(s); is("pieces after a start", Updates.phase(), Phase.READY);
    PieceStore.have.add("gc"); Updates.install(a); settle(); is("a console came meanwhile", Updates.phase() + " " + Updates.problem().why + " " + Install.commits, "FAILED PIECES 0");
    found(s); is("one more to get", Updates.phase() + " " + (Updates.size() - Updates.done()), "PAUSED " + base); PieceStore.have.remove("gc"); found(s);
    // a small update that does not work: said, and then the whole piece
    Offer u = offer("v2.1.13", "good.patch"); u.pieces = List.of(want("v2.1.13", "base.split", "3decker-nx-2.1.13-base.split"), want("v2.1.13", "new.zip", "3decker-nx-2.1.13-piece-psp.split"), want("v2.1.13", "damaged2.patch", "update-piece-psp-2.1.7-to-2.1.13-" + from + ".patch"));
    found(u); Updates.download(a, false); settle(); is("a bad small piece", Updates.phase() + " " + Updates.problem().why + " " + Updates.size(), "FAILED PATCH " + (new File(rel, "new.zip").length() + base));
    Updates.download(a, false); settle(); is("the whole piece", Updates.phase(), Phase.READY);
    Updates.install(a); settle(); is("all in one step", Updates.phase() + " " + Install.last + " " + Install.commits + " " + (dev.nxnative.android.UpdateSavesUi.copies - before), "INSTALLING true base.apk split_psp.apk 1 2");
    var ph = Updates.class.getDeclaredField("phase"); ph.setAccessible(true); ph.set(null, Phase.FOUND); PieceStore.have = null; Install.commits = 0; copies = dev.nxnative.android.UpdateSavesUi.copies; found(o);
    Install.pieces = false; Updates.download(a, false); settle(); Updates.install(a); settle(); is("the one APK: as before", Updates.phase() + " " + Install.commits + " " + (dev.nxnative.android.UpdateSavesUi.copies - copies), "INSTALLING 1 1");
    // Android's question was cancelled: the download is kept, as the page says, also at the next start, which offers it without downloading; its APK is whole
    File apk = ApkDownload.apk(new File(a.getCacheDir(), "app-update")); var tidy = Updates.class.getDeclaredMethod("tidy", android.content.Context.class); tidy.setAccessible(true);
    Install.told.failed(new Problem(Problem.Why.ABORTED, "")); is("cancelled", Updates.phase() + " " + Updates.problem().why + " " + Updates.says(), "FAILED ABORTED HERE");
    tidy.invoke(null, a); ph.set(null, Phase.NONE); found(o); is("kept at the next start", Updates.phase() + " " + sha(apk), "READY " + o.apk.sha256);
    Updates.install(a); settle(); is("and installs", Updates.phase() + " " + Install.commits, "INSTALLING 2"); Install.told.failed(new Problem(Problem.Why.ABORTED, ""));
    // a newer release came meanwhile: the old one is not offered; the version in hand is that release: it goes
    Offer v = offer("v2.1.14", "good.patch"); found(v); is("a newer one", Updates.phase() + " " + Updates.done(), "FOUND 0");
    a.getSharedPreferences("", 0).edit().putString("installing_version", "2.1.7"); tidy.invoke(null, a); is("gone once installed", apk.exists(), false);
    // a release with no small update at all: the whole one, and no word about one
    Offer n = offer("v2.1.15", "good.patch"); n = new Offer(n.tag, n.version, "", "3decker-nx.apk", "https://github.com/x/new.zip", n.apk.size, n.apk.sha256, "GitHub", null, false, n.apkHost, List.of());
    found(n); is("no small one", Updates.phase() + " " + Updates.says() + " " + Updates.size(), "FOUND PLAIN " + n.apk.size); Updates.download(a, false); is("it comes", Updates.says(), Updates.Says.PLAIN); settle(); is("it is here", Updates.phase() + " " + Updates.says(), "READY HERE");
    // its file went meanwhile: it is downloaded again, and the page says its size again
    apk.delete(); Updates.install(a); settle(); is("the file is gone", Updates.phase() + " " + Updates.problem().why + " " + Updates.says() + " " + Updates.size(), "FAILED MISMATCH PLAIN " + n.apk.size);
    System.out.println(bad == 0 ? "ok" : bad + " failed"); System.exit(bad == 0 ? 0 : 1);
  }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class States(unittest.TestCase):
    def test_no_way_by_hand_for_an_app_in_pieces(self):
        """Its failure has no button to the release page, where the one APK is"""
        s = (APP / 'main/java/dev/peanuts/ui/UpdatePage.java').read_text(encoding='utf-8')
        s = s[s.index('private void failed('):]
        self.assertLess(s.index('if (p.why == Problem.Why.PIECES) { buttons(main("Not now", this::finish)); return; }'), s.index('switch (p.why.next)'))

    def test_states(self):
        with tempfile.TemporaryDirectory(prefix='updatestates_') as t:
            t = Path(t); src, rel = t / 'src', t / 'rel'; rel.mkdir(); (rel / 'releases.json').write_text('[]'); (rel / 'base.split').write_bytes(b'the base' * 50); (t / 'root/cache').mkdir(parents=True)
            fix = APP / 'jvmtest/resources/patch'
            shutil.copyfile(fix / 'new.zip', rel / 'new.zip'); good = (fix / 'update.patch').read_bytes(); (rel / 'good.patch').write_bytes(good)
            for n in ('damaged.patch', 'damaged2.patch'): (rel / n).write_bytes(good[:-40] + bytes(40))   # what the release lists, and no patch
            files = [UPDATE / f'{n}.java' for n in REAL]
            for name, body in {**STANDINS, 'dev.peanuts.update.StatesTest': None}.items():
                f = src / (name.replace('.', '/') + '.java'); f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(TEST if body is None else f'package {name.rpartition(".")[0]};\n{body}', encoding='utf-8'); files.append(f)
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'out')] + [str(f) for f in files], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', str(t / 'out'), 'dev.peanuts.update.StatesTest', str(rel), str(t / 'root'), str(fix / 'old.zip')], capture_output=True, text=True, timeout=180)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
