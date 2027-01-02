"""3DECKER-NX: the settings files keep everything when several processes of the app read and write them (dev.peanuts.SafePrefs, PrefsXml).

Android's own SharedPreferences loses a whole file when one process loads it while another writes it. Here the real SafePrefs runs in several JVMs over the same file, a few
stand-in Android classes under it, with one of them killed at random moments; a copy of Android's way (AndroidWay) in the same run must lose settings, which shows
that the run would catch it. Then one process: values, listeners, a first start, damaged and missing files. Skipped without a JDK.
SAFE_PREFS_SECONDS: how long the processes run (6)."""
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
PN = SRC / 'main/java/dev/peanuts'
SECONDS = float(os.environ.get('SAFE_PREFS_SECONDS', '6'))
STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { public java.io.File d; public java.io.File getDataDir() { return d; } public java.io.File getNoBackupFilesDir() { return new java.io.File(d, "no_backup"); } }',
    'android/content/SharedPreferences.java': '''package android.content; import java.util.*; public interface SharedPreferences { Map<String, ?> getAll(); String getString(String k, String d); Set<String> getStringSet(String k, Set<String> d);
        int getInt(String k, int d); long getLong(String k, long d); float getFloat(String k, float d); boolean getBoolean(String k, boolean d); boolean contains(String k); Editor edit();
        void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l); void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l);
        interface OnSharedPreferenceChangeListener { void onSharedPreferenceChanged(SharedPreferences p, String k); }
        interface Editor { Editor putString(String k, String v); Editor putStringSet(String k, Set<String> v); Editor putInt(String k, int v); Editor putLong(String k, long v); Editor putFloat(String k, float v);
            Editor putBoolean(String k, boolean v); Editor remove(String k); Editor clear(); boolean commit(); void apply(); } }''',
    'android/app/Activity.java': 'package android.app; public class Activity { }',
    'android/os/Bundle.java': 'package android.os; public class Bundle { }',
    'android/app/Application.java': '''package android.app; import android.os.Bundle; public class Application { public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c) {}
        public interface ActivityLifecycleCallbacks { void onActivityCreated(Activity a, Bundle b); void onActivityStarted(Activity a); void onActivityResumed(Activity a); void onActivityPaused(Activity a);
            void onActivityStopped(Activity a); void onActivitySaveInstanceState(Activity a, Bundle b); void onActivityDestroyed(Activity a); } }''',
    'android/os/Looper.java': 'package android.os; public class Looper { static final Looper M = new Looper(); public static Looper myLooper() { return M; } public static Looper getMainLooper() { return M; } }',
    'android/os/Handler.java': 'package android.os; public class Handler { public Handler(Looper l) {} public boolean post(Runnable r) { r.run(); return true; } }',
    'android/util/Log.java': '''package android.util; public class Log { static int p(String m) { System.err.println(m); return 0; } public static int i(String t, String m) { return p(m); }
        public static int w(String t, String m) { return p(m); } public static int e(String t, String m) { return p(m); } }''',
    'android/system/ErrnoException.java': 'package android.system; public class ErrnoException extends Exception { public final int errno; public ErrnoException(String f, int e) { super(f); errno = e; } }',
    'android/system/OsConstants.java': 'package android.system; public class OsConstants { public static final int ENOENT = 2; }',
    'android/system/StructTimespec.java': 'package android.system; public class StructTimespec { public long tv_sec, tv_nsec; }',
    'android/system/StructStat.java': 'package android.system; public class StructStat { public long st_ino, st_size; public StructTimespec st_mtim = new StructTimespec(); }',
    # Windows has no inode and lets nobody rename over a file that is open: the creation time, and a few tries
    'android/system/Os.java': '''package android.system; import java.io.*; import java.nio.file.*; import java.nio.file.attribute.*; public class Os {
        static final java.lang.reflect.Field PATH; static { try { PATH = FileInputStream.class.getDeclaredField("path"); PATH.setAccessible(true); } catch (Exception e) { throw new Error(e); } }
        static ThreadLocal<String> last = new ThreadLocal<>();
        public static StructStat stat(String p) throws ErrnoException { last.set(p); return of(p); }
        static StructStat of(String p) throws ErrnoException { for (int i = 0; ; i++) try { BasicFileAttributes a = Files.readAttributes(Paths.get(p), BasicFileAttributes.class); StructStat s = new StructStat();
            s.st_size = a.size(); s.st_ino = a.fileKey() != null ? a.fileKey().hashCode() : a.creationTime().to(java.util.concurrent.TimeUnit.NANOSECONDS);
            s.st_mtim.tv_nsec = a.lastModifiedTime().to(java.util.concurrent.TimeUnit.NANOSECONDS); return s; } catch (NoSuchFileException e) { throw new ErrnoException("stat", 2); }
            catch (IOException e) { if (i > 200) throw new ErrnoException("stat " + e, 5); nap(); } }
        static final java.lang.reflect.Field FD; static { try { FD = FileDescriptor.class.getDeclaredField("fd"); FD.setAccessible(true); } catch (Exception e) { throw new Error(e); } }
        /** The file that is open, as Android's, on a system with /proc: by its name it could already be another process' newer one. Windows lets nobody replace an open file: the path just asked for */
        public static StructStat fstat(FileDescriptor f) throws ErrnoException { try { String p = "/proc/self/fd/" + FD.getInt(f); return of(new File(p).exists() ? p : last.get()); } catch (IllegalAccessException e) { throw new Error(e); } }
        public static void rename(String a, String b) throws ErrnoException { for (int i = 0; ; i++) try { Files.move(Paths.get(a), Paths.get(b), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE); return; }
            catch (IOException e) { if (i > 2000) throw new ErrnoException("rename " + e, 5); nap(); } }
        static void nap() { try { Thread.sleep(1); } catch (InterruptedException e) { } } }''',
    'dev/peanuts/Run.java': r'''package dev.peanuts; import android.content.*; import java.io.*; import java.nio.file.*; import java.util.*; public class Run {
    static File dir; static boolean safe;
    static SharedPreferences sp(String n) { Context c = new Context(); c.d = dir; return SafePrefs.open(c, n); }
    /** Android's SharedPreferencesImpl with MODE_MULTI_PROCESS: its steps on the disk, one after the other */
    static class AndroidWay { final File f, b; Map<String, Object> m = new HashMap<>(); long seen = -1; AndroidWay(File f) { this.f = f; b = new File(f.getPath() + ".bak"); }
        void load() { long s = f.lastModified() ^ f.length(); if (s == seen && seen != -1) return; if (b.exists()) { f.delete(); b.renameTo(f); }
            try { PrefsXml x = new PrefsXml(new String(Files.readAllBytes(f.toPath()), "UTF-8")); m = x.whole ? new HashMap<>(x.map) : new HashMap<>(); } catch (IOException e) { m = new HashMap<>(); } seen = f.lastModified() ^ f.length(); }
        void commit(String k, Object v) { m.put(k, v); if (f.exists()) { if (!b.exists()) { if (!f.renameTo(b)) return; } else f.delete(); }
            try (FileOutputStream o = new FileOutputStream(f)) { o.write(PrefsXml.text(m).getBytes("UTF-8")); o.getFD().sync(); } catch (IOException e) { f.delete(); return; } seen = f.lastModified() ^ f.length(); b.delete(); } }
    static void worker(String me) throws Exception {   // counts up in a key of its own; every other key must be there at each read
        AndroidWay old = new AndroidWay(new File(dir, "shared_prefs/many.xml")); String key = "n@" + me; Random r = new Random(); int lost = 0;
        for (;;) { Map<String, ?> all; if (safe) all = sp("many").getAll(); else { old.load(); all = old.m; }
            for (int i = 0; i < 200; i++) if (!("v" + i).equals(all.get("k" + i))) { System.out.println("LOST k" + i + " of " + all.size()); System.out.flush(); lost++; break; }
            Object o = all.get(key); int n = o == null ? 0 : (Integer) o; n++;
            System.out.println("try " + n); System.out.flush();
            if (!safe) old.commit(key, n); else if (r.nextInt(4) == 0) { sp("many").edit().putInt(key, n).putString("a@" + me, "x" + n).apply(); if (sp("many").getInt(key, 0) != n) System.out.println("LOST own apply"); while (!sp("many").edit().commit()) System.out.println("late"); }
            else if (!sp("many").edit().putInt(key, n).commit()) while (!sp("many").edit().commit()) System.out.println("late");   // not written in its time, and said so: a busy PC
            System.out.println("did " + n); System.out.flush(); } }
    static void is(Object a, Object b) { if (!Objects.equals(a, b)) throw new AssertionError(a + " is not " + b); }
    static void put(String n, String t) throws IOException { File f = new File(dir, n); f.getParentFile().mkdirs(); Files.write(f.toPath(), t.getBytes("UTF-8")); }
    static String stamp(File f) throws Exception { android.system.StructStat s = android.system.Os.stat(f.getPath()); return s.st_ino + " " + s.st_size + " " + s.st_mtim.tv_sec + " " + s.st_mtim.tv_nsec; }
    static String get(String n) throws IOException { return new String(Files.readAllBytes(new File(dir, n).toPath()), "UTF-8"); }
    /** The value is in the file. Only when settle() gave up at its limit (a PC that stood still) is it waited for, WAIT_MS at most: a write that never comes still fails */
    static final long WAIT_MS = 30000;
    static void written(String n, String k, Object v, boolean gaveUp) throws Exception { long end = System.nanoTime() + (gaveUp ? WAIT_MS * 1000000L : 0); Object o;
        while (!Objects.equals(o = new PrefsXml(get("shared_prefs/" + n + ".xml")).map.get(k), v) && System.nanoTime() < end) Thread.sleep(5);
        if (gaveUp) System.err.println("settle() gave up: " + k + " = " + v + (Objects.equals(o, v) ? " came later" : " never came")); is(o, v); }
    /** All changes are written, in 10 s: the writing thread may be at one of its own tries, and a commit() that does not wait then says false */
    static void done(String n) throws Exception { boolean ok = false; for (int i = 0; i < 500 && !(ok = sp(n).edit().commit()); i++) Thread.sleep(20); is(ok, true); }
    static void one() throws Exception {
        is(sp("first").getAll().size(), 0); is(new File(dir, "shared_prefs/first.xml").exists(), false);   // a first start, or Clear data
        String odd = "a<b>&\"'\n\t\u001f \u00e1\ud83d\ude00 "; Set<String> set = new HashSet<>(Arrays.asList("", odd, "z"));
        SharedPreferences p = sp("first"); List<String> heard = new ArrayList<>(); SharedPreferences.OnSharedPreferenceChangeListener l = (q, k) -> heard.add(k); p.registerOnSharedPreferenceChangeListener(l);
        is(p.edit().putString("s", odd).putString(odd, "").putInt("i", -7).putLong("l", 1L << 40).putFloat("f", 1.5f).putBoolean("b", true).putStringSet("set", set).putStringSet("none", new HashSet<>()).commit(), true);
        is(heard.size(), 8); heard.clear();
        PrefsXml x = new PrefsXml(get("shared_prefs/first.xml")); is(x.whole, true); is(x.map, p.getAll()); is(x.map.get("s"), odd); is(x.map.get("set"), set); is(x.map.get("none"), new HashSet<>()); is(x.map.get(odd), "");
        is(get("no_backup/settings/first.good"), get("shared_prefs/first.xml"));
        p.edit().putInt("i", -7).commit(); is(heard.size(), 0);   // nothing changed
        p.edit().putInt("i", 8).putString("s", null).apply(); is(p.getInt("i", 0), 8); is(p.contains("s"), false); is(heard.size(), 2);
        for (int i = 0; i < 20; i++) { p.edit().putInt("soon", i).apply(); long b = System.nanoTime(); SafePrefs.settle(); boolean gaveUp = System.nanoTime() - b >= SafePrefs.LOCK_MS * 1000000L; written("first", "soon", i, gaveUp); }   // written before a process that ends now
        p.edit().putInt("kept", 1).clear().commit(); is(p.getAll().toString(), "{kept=1}"); is(new PrefsXml(get("shared_prefs/first.xml")).map.toString(), "{kept=1}");
        try { p.getString("kept", ""); is(1, 2); } catch (ClassCastException e) { }
        p.unregisterOnSharedPreferenceChangeListener(l); heard.clear(); p.edit().putInt("q", 1).commit(); is(heard.size(), 0);
        // what Android writes, and what another tool may
        put("shared_prefs/droid.xml", "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <int name=\"a\" value=\"1\" />\n    <string name=\"t\">x &amp; y&#10;z</string>\n    <set name=\"g\">\n        <string>1</string>\n    </set>\n    <null name=\"n\" />\n    <string name='e'/>\n</map>\n");
        is(new TreeMap<>(sp("droid").getAll()).toString(), "{a=1, e=, g=[1], t=x & y\nz}");
        for (int i = 0; i < 100 && !new File(dir, "no_backup/settings/droid.good").exists(); i++) Thread.sleep(20);
        is(new PrefsXml(get("no_backup/settings/droid.good")).map.size(), 4);   // a copy from the first start after the update, before any write
        // another process wrote it: seen, and this one's write keeps it
        SharedPreferences d = sp("droid"); put("shared_prefs/droid.xml", PrefsXml.text(new HashMap<>(Map.of("a", 2, "theirs", "yes")))); is(d.edit().putInt("mine", 3).commit(), true);
        is(new TreeMap<>(sp("droid").getAll()).toString(), "{a=2, mine=3, theirs=yes}");
        // two files one after the other with the same number, size and time (a number used again within one tick of the clock): a write still keeps what the other process wrote
        SharedPreferences w = sp("twin"); w.edit().putInt("theirs", 1).putInt("mine", 1).commit(); File tf = new File(dir, "shared_prefs/twin.xml"); long size = tf.length(); String at = stamp(tf); java.nio.file.attribute.FileTime tt = Files.getLastModifiedTime(tf.toPath());
        put("shared_prefs/twin.xml", get("shared_prefs/twin.xml").replace("name=\"theirs\" value=\"1\"", "name=\"theirs\" value=\"2\"")); Files.setLastModifiedTime(tf.toPath(), tt); is(tf.length(), size); is(stamp(tf), at);
        is(w.edit().putInt("mine", 2).commit(), true); is(new TreeMap<>(new PrefsXml(get("shared_prefs/twin.xml")).map).toString(), "{mine=2, theirs=2}");
        // and it cannot happen between two writes: the time of a file is always after the one before it, also when that one is ahead of the clock
        Files.setLastModifiedTime(tf.toPath(), java.nio.file.attribute.FileTime.fromMillis(System.currentTimeMillis() + 3600000));
        for (int i = 3; i < 6; i++) { long was = Files.getLastModifiedTime(tf.toPath()).to(java.util.concurrent.TimeUnit.MICROSECONDS); is(w.edit().putInt("mine", i).commit(), true); is(Files.getLastModifiedTime(tf.toPath()).to(java.util.concurrent.TimeUnit.MICROSECONDS) > was, true); is(sp("twin").getInt("mine", 0), i); }
        // damaged, cut short, empty or missing while it runs: put back whole, by a read or by a write
        for (String bad : new String[] {"", "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <int name=\"a\" value=\"2\" />\n    <str", "\0\0\0\0", null}) for (boolean write : new boolean[] {false, true}) {
            if (bad == null) new File(dir, "shared_prefs/droid.xml").delete(); else put("shared_prefs/droid.xml", bad);
            if (write) is(d.edit().putBoolean("w", true).commit(), true);
            is(sp("droid").getString("theirs", "no"), "yes"); is(new PrefsXml(get("shared_prefs/droid.xml")).map.get("mine"), 3); }
        // an older version's write was cut: its .bak is the settings; but a whole file is newer than its .bak
        put("shared_prefs/cut.xml", "<?xml"); put("shared_prefs/cut.xml.bak", PrefsXml.text(new HashMap<>(Map.of("a", 5)))); is(sp("cut").getInt("a", 0), 5); is(new File(dir, "shared_prefs/cut.xml.bak").exists(), false);
        put("shared_prefs/both.xml", PrefsXml.text(new HashMap<>(Map.of("a", 6)))); put("shared_prefs/both.xml.bak", PrefsXml.text(new HashMap<>(Map.of("a", 5)))); is(sp("both").getInt("a", 0), 6); is(new File(dir, "shared_prefs/both.xml.bak").exists(), false);
        // damaged with no copy: what can be read stays
        put("shared_prefs/part.xml", "<map><int name=\"a\" value=\"1\" /><string name=\"b\">x"); is(sp("part").getAll().toString(), "{a=1}"); is(new PrefsXml(get("shared_prefs/part.xml")).whole, true);
        // the same, and the repair cannot be written (a full disk): nothing is taken for a first start, by this process or the next one, and it is repaired once it can be
        StringBuilder three = new StringBuilder("<map>\n"); for (int i = 0; i < 300; i++) three.append("    <int name=\"k" + i + "\" value=\"" + i + "\" />\n"); String cut = three + "    <str";
        for (String n : new String[] {"full", "full2"}) { put("shared_prefs/" + n + ".xml", cut); new File(dir, "no_backup/settings/" + n + ".new/x").mkdirs(); }
        is(sp("full").getAll().size(), 300); is(get("shared_prefs/full.xml"), cut); is(sp("full").edit().putInt("one", 1).commit(), false); is(sp("full").getAll().size(), 301); is(get("shared_prefs/full.xml"), cut);
        is(new SafePrefs(new File(dir, "shared_prefs"), new File(dir, "no_backup/settings"), "full2", false).edit().putInt("one", 1).commit(), false); is(get("shared_prefs/full2.xml"), cut);
        for (String n : new String[] {"full", "full2"}) { new File(dir, "no_backup/settings/" + n + ".new/x").delete(); new File(dir, "no_backup/settings/" + n + ".new").delete(); }
        sp("full").edit().putInt("two", 2).commit(); done("full");
        is(new PrefsXml(get("shared_prefs/full.xml")).map.size(), 302); for (int i = 0; i < 500 && !(new PrefsXml(get("shared_prefs/full2.xml")).map.containsKey("one")); i++) Thread.sleep(20);   // the change that could not be written waits, and is written by the writing thread's next try
        PrefsXml two = new PrefsXml(get("shared_prefs/full2.xml")); is(two.whole, true); is(two.map.size(), 301); is(two.map.get("one"), 1); is(sp("full2").getAll().size(), 301); is(get("no_backup/settings/full2.xml.damaged"), cut);
        // another program's file is only looked at
        put("shared_prefs/azahar.xml", "<map><int"); put("shared_prefs/azahar.xml.bak", "<map><int name=\"a\" value=\"1\" /></map>"); Context c = new Context(); c.d = dir;
        is(SafePrefs.look(c, "azahar").getInt("a", 0), 1); is(get("shared_prefs/azahar.xml"), "<map><int"); is(new File(dir, "shared_prefs/azahar.xml.bak").exists(), true);
        // many threads of one process, commit and apply
        Thread[] t = new Thread[6]; for (int i = 0; i < t.length; i++) { int me = i; t[i] = new Thread(() -> { for (int n = 1; n <= 40; n++) { SharedPreferences.Editor e = sp("threads").edit().putInt(me + "." + n, n); if (n % 2 == 0) e.commit(); else e.apply(); is(sp("threads").getInt(me + "." + n, 0), n); } }); t[i].start(); }
        for (Thread y : t) y.join(); done("threads"); is(new PrefsXml(get("shared_prefs/threads.xml")).map.size(), 240);
        long b = System.nanoTime(); for (int i = 0; i < 20000; i++) sp("threads").getInt("0.1", 0); System.err.println("open and read: " + (System.nanoTime() - b) / 20000 + " ns"); }
    static void held() throws Exception {   // another process stopped with the lock: a bounded wait, the change counts here, and is written once the lock is free
        sp("held").edit().putInt("a", 1).commit(); System.out.println("ready"); System.out.flush(); System.in.read();
        long b = System.nanoTime(); boolean ok = sp("held").edit().putInt("b", 2).commit(); long ms = (System.nanoTime() - b) / 1000000; is(ok, false); is(ms >= 1900 && ms < 3500, true); is(sp("held").getInt("b", 0), 2);
        b = System.nanoTime(); is(sp("held").edit().putInt("c", 3).commit(), false); is((System.nanoTime() - b) / 1000000 < 500, true);   // no second wait
        b = System.nanoTime(); sp("held").getInt("a", 0); is((System.nanoTime() - b) / 1000000 < 500, true); is(new PrefsXml(get("shared_prefs/held.xml")).map.containsKey("b"), false);
        System.out.println("waited"); System.out.flush(); System.in.read(); for (int i = 0; i < 300 && !new PrefsXml(get("shared_prefs/held.xml")).map.containsKey("b"); i++) Thread.sleep(20);
        is(new PrefsXml(get("shared_prefs/held.xml")).map.size(), 3); System.out.println("written"); }
    static void hold() throws Exception { try (java.nio.channels.FileChannel c = new RandomAccessFile(new File(dir, "no_backup/settings/held.lock"), "rw").getChannel()) { c.lock(); System.out.println("holds"); System.out.flush(); Thread.sleep(60000); } }
    public static void main(String[] a) throws Exception { dir = new File(a[0]); safe = !a[1].equals("old"); switch (a[1]) { case "one": one(); System.out.println("ok"); System.exit(0); case "held": held(); System.exit(0); case "hold": hold(); default: worker(a[2]); } } }''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SafePrefs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); cls.addClassCleanup(t.cleanup)
        d = cls.d = Path(t.name)
        for name, text in STUBS.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text(text, encoding='utf-8', newline='')
        r = javarun.run(['javac', '-d', str(d / 'c'), *(str(d / n) for n in STUBS), *(str(PN / n) for n in ('SafePrefs.java', 'PrefsXml.java', 'PrefsFiles.java', 'LogTags.java'))], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def java(self, box, *args):
        return ['java', '--add-opens', 'java.base/java.io=ALL-UNNAMED', '-XX:TieredStopAtLevel=1', '-Xmx128m', '-cp', str(self.d / 'c'), 'dev.peanuts.Run', str(box), *args]

    def test_one_process(self):
        r = javarun.run(self.java(self.d / 'one', 'one'), capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def stacks(self, ps):
        """Where each process is while none writes, and who holds the file's lock: in the disk's flush (FileDescriptor.sync) it is the disk; anywhere else, or with no holder, it is ours"""
        out = []
        try: out += [f'lock: {x}' for x in Path('/proc/locks').read_text().splitlines() if any(f' {p.pid} ' in x for p in ps.values())]
        except OSError: pass
        for n, p in ps.items():   # the system's own view first: it answers also for a process that jstack cannot reach. State D, waiting in the file system or its journal: the disk
            for t in sorted(Path(f'/proc/{p.pid}/task').glob('*')):
                try: out.append(f'{n} {p.pid} thread {(t / "comm").read_text().strip()}: ' + (t / 'stat').read_text().rsplit(')', 1)[1].split()[0] + ' ' + (t / 'wchan').read_text())
                except OSError: pass
        for n, p in ps.items():
            try: r = subprocess.run(['jstack', str(p.pid)], capture_output=True, text=True, timeout=20).stdout
            except (OSError, subprocess.TimeoutExpired) as e: out.append(f'{n} {p.pid}: no stack, {type(e).__name__}'); continue
            for b in r.split('\n\n'):
                if b.startswith(('"main"', '"settings-write"')): out.append(f'{n} {p.pid} ' + b.split('"')[1] + ': ' + ' < '.join(re.findall(r'at (?:\S+/)?([\w.$]+)\(', b)[:8]))
        return '\n'.join(out)

    def many(self, way):
        """Three processes on one file, one of them killed again and again; the keys lost, and how many writes there were"""
        box = self.d / way; (box / 'shared_prefs').mkdir(parents=True)
        f = box / 'shared_prefs/many.xml'
        f.write_text('<map>' + ''.join(f'<string name="k{i}">v{i}</string>' for i in range(200)) + '</map>', encoding='utf-8')
        seen = {}; lost = []; kills = 0; rnd = random.Random(7)
        outs = {}

        def start(n):
            outs[n] = open(box / f'{n}.out', 'ab')
            return javarun.Popen(self.java(box, way, n), stdout=outs[n], stderr=outs[n])
        ps = {n: start(n) for n in 'ABC'}
        did = lambda: sum((box / f'{n}.out').read_bytes().count(b'did ') for n in 'ABC')
        t0 = moved = time.time(); had = 0; stalls = []
        while time.time() < t0 + SECONDS or had <= 20 and time.time() < t0 + 60:   # a PC that is busy on its disk: longer, and never fewer writes
            time.sleep(0.4 + rnd.random() * 0.5)
            if (now := did()) > had: had = now; moved = time.time()
            elif time.time() - moved > 2 and len(stalls) < 3: stalls.append(f'no write for {time.time() - moved:.1f} s\n' + self.stacks(ps)); moved = time.time()   # before the kill: C may be the one that holds the lock
            k = time.time(); ps['C'].kill(); ps['C'].wait(); k = time.time() - k; outs['C'].close(); kills += 1
            if k > 1: stalls.append(f'C took {k:.1f} s to end after the kill')   # it waits inside the system, most likely for the disk
            ps['C'] = start('C')
        for n, p in ps.items(): p.kill(); p.wait(); outs[n].close()
        writes = 0
        for n in 'ABC':
            said = tried = 0   # the last one it said was written, and the last one it began: it may be killed between the two, also several times in a row. What it reads is one of them, never less than what it said
            out = (box / f'{n}.out').read_text(encoding='utf-8')
            lost += [f'{n}: {x}' for x in re.findall(r'LOST.*', out)]
            for what, v in re.findall(r'(try|did) (\d+)', out):
                v = int(v)
                if what == 'did': said = v; tried = max(tried, v); writes += 1; continue
                if not (said < v and tried <= v <= tried + 1): lost.append(f'{n}: it read {v - 1}, with {said} written and {tried} begun')
                tried = v
            seen[n] = said, tried
        text = f.read_text(encoding='utf-8') if f.exists() else ''
        for i in range(200):
            if f'name="k{i}">v{i}<' not in text: lost.append(f'k{i} at the end')
        if not text.rstrip().endswith('</map>'): lost.append('cut short at the end')
        for n, v in seen.items():
            m = re.search(rf'name="n@{n}" value="(\d+)"', text)
            if not m and not v[0]: continue   # it never said that it wrote: its key may not be there yet
            if not m or not v[0] <= int(m[1]) <= v[1]: lost.append(f'{n} at the end: {m and m[1]}, with {v[0]} written and {v[1]} begun')
        late = sum((box / f'{n}.out').read_text(encoding='utf-8').count('late') for n in 'ABC')
        print(f'{way}: {late} late, {writes} writes, {kills} kills, {len(lost)} lost')
        for x in stalls: print('STALL', way, x)
        self.assertGreater(writes, 20, f'lost: {lost[:5]}; {stalls[:1]}')
        return lost

    def test_several_processes_lose_nothing(self):
        self.assertEqual(self.many('safe')[:5], [])

    def test_androids_way_loses(self):
        self.assertNotEqual(self.many('old'), [], 'this run would not have caught the fault')

    def test_a_held_lock_never_hangs(self):
        box = self.d / 'held'
        p = javarun.Popen(self.java(box, 'held'), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.assertEqual(p.stdout.readline().strip(), 'ready')
        h = javarun.Popen(self.java(box, 'hold'), stdout=subprocess.PIPE, text=True)
        self.assertEqual(h.stdout.readline().strip(), 'holds')
        p.stdin.write('\n'); p.stdin.flush()
        self.assertEqual(p.stdout.readline().strip(), 'waited')
        h.kill(); h.wait(); h.stdout.close()   # the lock goes with its process
        p.stdin.write('\n'); p.stdin.flush()
        self.assertEqual(p.stdout.readline().strip(), 'written')
        p.wait(); p.stdin.close(); p.stdout.close()


class Everywhere(unittest.TestCase):
    def test_no_other_way_in(self):
        """Every settings file is opened through SafePrefs; Dolphin's own, in its process, stays with Android's"""
        bad = []
        for f in SRC.rglob('*.java'):
            if 'jvmtest' in f.parts or f.name == 'SafePrefs.java': continue
            for line in f.read_text(encoding='utf-8').splitlines():
                if line.lstrip().startswith(('*', '//', '/*')): continue
                if re.search(r'\b(getSharedPreferences|getDefaultSharedPreferences|getPreferences|deleteSharedPreferences)\(', line.split(' // ')[0]) and '_preferences"' not in line: bad.append(f'{f.name}: {line.strip()[:120]}')
        self.assertEqual(bad, [])

    def test_switch_2_side(self):
        s2 = (SRC / 'main/java/dev/nxnative/android/S2.java').read_text(encoding='utf-8')
        self.assertIn('getField("prefs").set(null, open)', s2)
        app = (SRC / 'main/java/dev/nxnative/android/NxApp.java').read_text(encoding='utf-8')
        self.assertLess(app.index('S2.files();'), app.index('ConsoleDrivers.atStart(this);'))


if __name__ == '__main__': unittest.main()
