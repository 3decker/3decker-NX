"""Automatic save backups (AutoBackup): the newest five of each user's save stay, and an update's save backup takes in every console's folder. Also what a
save's backup or restore does when its screen is rebuilt meanwhile (SaveUi.closed)."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
J = SRC / 'main/java/dev/nxnative/android'


def read(name):
    return (J / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Prune(unittest.TestCase):
    def test_each_user_keeps_five(self):
        with tempfile.TemporaryDirectory(prefix='autobackup_') as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            javarun.run(['javac', '-d', str(out), str(J / 'SaveStore.java'), str(J / 'CopyTree.java'),
                         str(SRC / 'jvmtest/java/dev/nxnative/android/AutoBackupPruneJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.AutoBackupPruneJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


STUBS = {
    'android/content/Context.java': """package android.content; public class Context { public Context getApplicationContext() { return this; } public java.io.File getFilesDir() { return new java.io.File("private"); } public java.io.File getNoBackupFilesDir() { return new java.io.File("."); } }""",
    'android/content/SharedPreferences.java': """package android.content;
public class SharedPreferences {
    public final java.util.Map<String, Object> m = new java.util.TreeMap<>();
    public String getString(String k, String d) { return m.containsKey(k) ? (String) m.get(k) : d; }
    public boolean getBoolean(String k, boolean d) { return m.containsKey(k) ? (Boolean) m.get(k) : d; }
    public long getLong(String k, long d) { return m.containsKey(k) ? (Long) m.get(k) : d; }
    public Editor edit() { return new Editor(); }
    public class Editor {
        public Editor putString(String k, String v) { m.put(k, v); return this; }
        public Editor putBoolean(String k, boolean v) { m.put(k, v); return this; }
        public Editor putLong(String k, long v) { m.put(k, v); return this; }
        public Editor remove(String k) { m.remove(k); return this; }
        public void apply() {}
    }
}""",
    'android/util/Log.java': 'package android.util; public class Log { public static int i(String t, String m) { return 0; } public static int w(String t, String m) { return 0; } }',
    'dev/peanuts/LogTags.java': 'package dev.peanuts; public class LogTags { public static final String APP = "app"; }',
    'dev/peanuts/ui/Lang.java': """package dev.peanuts.ui; import android.content.Context;
public class Lang { public static String any(Context c, String s) { return s; }
    public static String format(Context c, String s, Object... v) { for (Object x : v) s = s.replaceFirst("\\\\{\\\\}", java.util.regex.Matcher.quoteReplacement(x.toString())); return s; } }""",
    'dev/nxnative/android/S2.java': 'package dev.nxnative.android; class S2 { static String t = ""; static String backupTrouble(android.content.Context c) { return t; } }',
    'dev/nxnative/android/T.java': r"""package dev.nxnative.android;
import android.content.Context;
import java.io.File;
import java.nio.file.Files;
import java.util.List;
class Prefs { static final android.content.SharedPreferences P = new android.content.SharedPreferences(); static android.content.SharedPreferences of(Context c) { return P; } }
class Game { String titleId, name; Game(String t, String n) { titleId = t; name = n; } }
class SessionStats {
    static final java.util.Map<String, Long> ends = new java.util.TreeMap<>();
    static java.util.Map<String, String> read(Context c, String id) { return ends.containsKey(id) ? java.util.Map.of("ended", "" + ends.get(id)) : null; }
}
class Folders { static String at = "app/saves/"; static File save(Context c, Game g) { return new File(at + g.titleId); } }
class UserSaves { static String user = ""; static File save(Context c, Game g) { return new File(Folders.at + g.titleId + user); } }
class AppStorage { static File root(Context c) { return new File("app"); } }
class Compat { static boolean all = true; static boolean allFiles() { return all; } }
class SaveUi {
    static boolean access; static int k;
    static boolean exports(Context c, Game g) { return !access; }
    static File target(Context c, Game g) { return new File(access ? "Switch2" : "app", "save-backups/" + g.titleId); }
    static String stamp() { return String.format("20261228-1000%02d", k++); }
}
class Sheet { Sheet setPositiveButton(String s, Object l) { return this; } Sheet show() { T.shown++; return this; } void setCanceledOnTouchOutside(boolean b) { } }
class Ui { static Sheet explain(Context a, String t, String m, String d) { T.said = t + "|" + m + "|" + d; return new Sheet(); } }
class MainActivity extends Context { boolean gone; boolean isFinishing() { return gone; } boolean isDestroyed() { return gone; } boolean hasWindowFocus() { return true; } void runOnUiThread(Runnable r) { r.run(); } }
class T {
    static int shown; static String said;
    static void yes(boolean b, String s) { if (!b) throw new AssertionError(s); }
    static int count(String d) { return SaveStore.list(new File(d)).size(); }
    static void write(File f, String s, long t) throws Exception { f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes()); f.setLastModified(t); }
    static void played(String id, long at) throws Exception { SessionStats.ends.put(id, at); write(new File("private/perf/" + id + ".tsv"), "x", at); }
    static void home(MainActivity a, List<Game> all) throws Exception { AutoBackup.afterSession(a, all); for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("auto-backup")) t.join(); }
    static int of(String id) { return count("app/save-backups/" + id); }
    static void sessions(MainActivity a) throws Exception {
        String A = "0100000000000A00", B = "0100000000000B00", O = "0100000000000C00"; List<Game> all = List.of(new Game(A, "a"), new Game(B, "b"), new Game(O, "old")); long t = 1700000000000L;
        for (String id : List.of(A, B, O)) write(new File("app/saves/" + id + "/slot"), "1", 1000);
        home(a, all); yes(of(A) + of(B) + of(O) == 0, "none played");
        played(O, t - 90000000); played(A, t); home(a, all); yes(of(A) == 1 && of(B) == 0 && of(O) == 0, "the first time: the session that just ended, not the whole library");
        // two games with no Home between them (All consoles, a shortcut): both; the older one not while it runs again, but the next time; a program's session is its application's
        write(new File("app/saves/" + A + "/slot"), "2", 2000); played(A, t + 60000); played(B.substring(0, 15) + "2", t + 120000);
        try (SaveStore.Lock l = SaveStore.tryLock(new File("app/saves/" + A))) { home(a, all); } yes(of(A) == 1 && of(B) == 1, "the older one runs: only the other");
        home(a, all); yes(of(A) == 2 && of(B) == 1, "then it too");
        write(new File("app/saves/" + A + "/slot"), "3", 3000); write(new File("app/saves/" + B + "/slot"), "3", 3000); home(a, all); yes(of(A) == 2 && of(B) == 1, "no session: nothing");
        played(A, t + 180000); played(B, t + 240000); home(a, all); yes(of(A) == 3 && of(B) == 2 && of(O) == 0, "both in one go");
        // coming from a version that only looked at the newest: from its last one on
        Prefs.P.m.remove("auto_backup_since"); write(new File("app/saves/" + A + "/slot"), "4", 4000); write(new File("app/saves/" + B + "/slot"), "4", 4000); played(A, t + 300000); played(B, t + 360000); home(a, all);
        yes(of(A) == 4 && of(B) == 3 && of(O) == 0, "after an update");
    }
    /** A session too short for SessionStats' figures (about 70 s): the start's own mark is enough, and the figures of a longer one do not make it two */
    static void shortSession(MainActivity a) throws Exception {
        String S = "0100000000000D00"; List<Game> all = List.of(new Game(S, "s")); File slot = new File("app/saves/" + S + "/slot");
        write(slot, "1", 1000); AutoBackup.started(a, S); yes(!SessionStats.ends.containsKey(S), "no figures"); home(a, all); yes(of(S) == 1, "a short session's save is copied: " + of(S));
        home(a, all); yes(of(S) == 1, "once"); Thread.sleep(5);
        AutoBackup.started(a, S); home(a, all); yes(of(S) == 1, "another one that saved nothing: no copy"); Thread.sleep(5);
        write(slot, "2", 2000); AutoBackup.started(a, S); played(S, System.currentTimeMillis() + 90000); home(a, all); yes(of(S) == 2, "a longer one with its figures: one copy");
        home(a, all); yes(of(S) == 2, "looked at");
    }
    /** The save folder out of the app's reach: the session stays, it is said once, and the copy is made when the folder can be read again */
    static void unreachable(MainActivity a) throws Exception {
        String U = "0100000000000E00"; List<Game> all = List.of(new Game(U, "u")); Folders.at = "sd/saves/"; File slot = new File("sd/saves/" + U + "/slot"); int n = shown; long t = System.currentTimeMillis() + 200000;
        write(slot, "1", 1000); played(U, t); Compat.all = false; home(a, all);
        yes(of(U) == 0 && shown == n + 1 && said.contains("cannot reach the folder with the save of u") && said.contains("The save is in: ") && !said.contains("cannot be read"), "said: " + said);
        home(a, all); home(a, all); yes(shown == n + 1 && !AutoBackup.say(a, all), "once"); yes(AutoBackup.trouble(a, all).endsWith(": u"), "Settings says it meanwhile");
        Compat.all = true; home(a, all); yes(of(U) == 1 && AutoBackup.failed(a, U) == null && shown == n + 1, "the access back: its copy");
        // an SD card that is out: the folder and the one it was in are gone (another card's folder: Windows renames none with a lock file open in it)
        Folders.at = "card/saves/"; write(new File("card/saves/" + U + "/slot"), "2", 2000); played(U, t + 60000); File card = new File("card"), out = new File("card-out"); yes(card.renameTo(out), "set up"); home(a, all);
        yes(of(U) == 1 && shown == n + 2 && !card.exists(), "said, and no empty folder made in its place"); yes(out.renameTo(card), "set up"); home(a, all); yes(of(U) == 2 && shown == n + 2, "the card back: its copy");
        // the folder there and no save in it: a game that never saved, nothing to say
        yes(AutoBackup.backup(a, new Game("0100000000000F00", "f")) && AutoBackup.failed(a, "0100000000000F00") == null, "nothing saved yet"); Folders.at = "app/saves/";
    }
    public static void main(String[] x) throws Exception {
        sessions(new MainActivity()); shortSession(new MainActivity()); unreachable(new MainActivity()); shown = 0; said = null;
        MainActivity a = new MainActivity(); Game g = new Game("0100", "A game"); List<Game> all = List.of(g);
        File slot = new File("app/saves/0100/slot"); String app = "app/save-backups/0100", shared = "Switch2/save-backups/0100";
        // without All files access: into the app's own folder, not skipped
        write(slot, "one", 1000);
        yes(AutoBackup.backup(a, g) && count(app) == 1, "a copy in the app's folder");
        yes(AutoBackup.failed(a, "0100") == null && !AutoBackup.say(a, all) && AutoBackup.trouble(a, all) == null, "nothing to say");
        yes(AutoBackup.line(a, g).contains("inside the app") && AutoBackup.where(false).contains("inside the app") && AutoBackup.where(true).contains("copied to save-backups"), "where the copies are");
        yes(AutoBackup.backup(a, g) && count(app) == 1, "an unchanged save is not copied again");
        // while the game holds its save (its own folder's lock, whichever user plays) nothing is copied, and the session is looked at again
        UserSaves.user = "_user_7"; write(new File("app/saves/0100_user_7/slot"), "seven", 1000);
        try (SaveStore.Lock l = SaveStore.tryLock(Folders.save(a, g))) { yes(!AutoBackup.backup(a, g) && count(app) == 1, "in use"); }
        yes(AutoBackup.backup(a, g) && count(app) == 2 && !SaveStore.inUse(Folders.save(a, g)), "the other user's save, and the lock given back");
        SaveStore.deleteTree(new File("app/save-backups/0100")); UserSaves.user = "";
        // the player's own copy and one from before a restore stay, whatever number of automatic ones follows
        SaveStore.backup(new File("app/saves/0100"), new File(app), "20200101-000000");
        SaveStore.backup(new File("app/saves/0100"), new File(app), "20200102-000000" + SaveStore.BEFORE_RESTORE);
        for (int i = 0; i < 8; i++) { write(slot, "n" + i, System.currentTimeMillis() + 60000 * (i + 1)); yes(AutoBackup.backup(a, g), "backed up"); }
        yes(count(app) == AutoBackup.KEEP + 2 && new File(app, "20200101-000000/main/slot").isFile() && new File(app, "20200102-000000" + SaveStore.BEFORE_RESTORE).isDirectory(), "only old automatic ones go");
        // the access allowed: the shared folder from now on, and the app's copies stay
        SaveUi.access = true;
        write(slot, "shared", System.currentTimeMillis() + 3600000);
        yes(AutoBackup.backup(a, g) && count(shared) == 1 && count(app) == AutoBackup.KEEP + 2 && AutoBackup.line(a, g).isEmpty(), "to the shared folder, the app's kept");
        // a name already there is never written over
        SaveUi.k--; write(slot, "again", System.currentTimeMillis() + 7200000);
        yes(AutoBackup.backup(a, g) && count(shared) == 2, "two copies with one time: both there");
        SaveUi.access = false;
        // a backup that fails: said once, in Settings until one works, the older copies as they were
        File aside = new File("aside"); yes(new File(app).renameTo(aside), "set up"); Files.write(new File(app).toPath(), new byte[1]);   // a file where the folder goes
        write(slot, "late", System.currentTimeMillis() + 10800000);
        yes(AutoBackup.backup(a, g), "looked at");
        yes(AutoBackup.trouble(a, all).endsWith(": A game") && AutoBackup.line(a, g).contains("did not work"), "Settings and the Saves tab say it");
        S2.t = "A Switch 2 game"; yes(AutoBackup.trouble(a, all).endsWith(": A game, A Switch 2 game") && AutoBackup.trouble(a, List.of()).endsWith(": A Switch 2 game"), "Settings names the Switch 2 games too"); S2.t = "";
        a.gone = true; yes(!AutoBackup.say(a, all) && shown == 0, "not on a screen that is gone"); a.gone = false;
        yes(AutoBackup.say(a, all) && shown == 1 && said.startsWith("No automatic backup made|The save of A game") && said.contains("save-backups"), "said: " + said);
        yes(!AutoBackup.say(a, all) && AutoBackup.backup(a, g) && !AutoBackup.say(a, all) && shown == 1, "once, also when the next one fails");
        AutoBackup.on(a, false); yes(AutoBackup.trouble(a, all) == null && AutoBackup.line(a, g).isEmpty(), "off: nothing"); AutoBackup.on(a, true);
        yes(new File(app).delete() && aside.renameTo(new File(app)) && AutoBackup.backup(a, g) && AutoBackup.trouble(a, all) == null, "tried again, and it works");
        yes(count(app) == AutoBackup.KEEP + 2, "the older copies are there");
        yes(Prefs.P.getString("auto_backup_failed_0100", null) == null && !Prefs.P.getBoolean("auto_backup_said_0100", false), "a later failure is said again");
        yes(AutoBackup.backup(a, new Game("0200", "No save")) && AutoBackup.failed(a, "0200") == null, "no save yet: no failure");
        System.out.println("ok");
    }
}""",
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Where(unittest.TestCase):
    """AutoBackup itself with stand-ins for Android's classes: where the copies go without All files access (#1497), and what a failed one says"""
    def test_run(self):
        with tempfile.TemporaryDirectory(prefix='autobackup_') as t:
            for name, code in STUBS.items():
                Path(t, 's', name).parent.mkdir(parents=True, exist_ok=True)
                Path(t, 's', name).write_text(code, encoding='utf-8', newline='')
            Path(t, 'run').mkdir()
            r = javarun.run(['javac', '-d', str(Path(t, 'c')), *(str(Path(t, 's', n)) for n in STUBS), str(J / 'AutoBackup.java'), str(J / 'SaveStore.java'), str(J / 'CopyTree.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.T'], capture_output=True, text=True, cwd=str(Path(t, 'run')))
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])

    def test_the_game_marks_its_start(self):   # a session under 70 s has no figures; a shader capture is not the player's session
        s = read('GameActivity.java')
        self.assertEqual(s.count('if (!dev.peanuts.build.ShaderCapture.active(this)) AutoBackup.started(this, id);'), 1)
        self.assertIn('if (samples < 20) return;', read('SessionStats.java'))   # the figures themselves as they were

    def test_the_folder_is_restore_saves_own(self):   # what it writes without access is what Restore saves lists
        s = read('SaveUi.java')
        self.assertIn('return exports(c, g) ? appBackups(c, g) : backups(g);', s)
        self.assertIn('l.addAll(SaveStore.list(appBackups(a, g)))', s)
        self.assertNotIn('ACTION_', read('AutoBackup.java'))   # no picker and no permission asked
        self.assertIn('!AutoBackup.say(this, games) && !offerPlayed() && !AfterPlay.ask', read('MainActivity.java'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Stop(unittest.TestCase):
    """A game that starts stops an automatic copy at any point, and only that; an unchanged save is not copied (both launchers' SaveStore)"""
    def run_it(self, j):
        with tempfile.TemporaryDirectory(prefix='autobackup_') as t:
            Path(t, 'd').mkdir()
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), *(str(j / n) for n in ('SaveStore.java', 'SaveLockWait.java', 'CopyTree.java') if (j / n).is_file()),
                             str(SRC / 'jvmtest/java/dev/nxnative/android/AutoBackupStopJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            # 4,000 files pass too, but each one is synced: minutes on a busy disk
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.AutoBackupStopJvmTest', 'run', str(Path(t, 'd')), '2000'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout[:3]), (0, 'ok '), r.stdout + r.stderr[-3000:])

    def test_switch_1(self): self.run_it(J)
    def test_switch_2(self): self.run_it(SRC.parents[2] / 's2/android/app/src/main/java/dev/nxnative/android')


class Source(unittest.TestCase):
    def test_prune_uses_it(self):
        self.assertIn('SaveStore.beyond(dir, SUFFIX, KEEP)', read('AutoBackup.java'))

    def test_update_backup_has_the_retro_consoles(self):
        self.assertIn('new File[] {Gba.dir(c), Nds.dir(c), N64.dir(c), Nes.dir(c), Snes.dir(c), Sega.dir(c), Ps1.dir(c), Dc.dir(c)}', read('UpdateSavesUi.java'))

        for folder in ('saves', 'states', 'resume'):   # resume: the automatic states (RetroState.auto)
            self.assertIn(f'new File(d, "{folder}")', read('UpdateSavesUi.java'))
        self.assertIn('new File(dir, "resume")', read('RetroState.java'))

    def test_a_rebuilt_screen_shows_no_sheet(self):
        """MainActivity is rebuilt when a phone is folded: dismissing the old one's dialog throws, and so does a new sheet on it"""
        self.assertNotRegex(read('SaveUi.java').split('static boolean closed(')[0], r'\bw\.dismiss\(\)')
        for f in ('SaveBulk.java', 'StorageUi.java', 'UpdateSavesUi.java'):
            for m in re.finditer(r'runOnUiThread\(\(\) -> \{(.{0,400})', read(f), re.S):
                self.assertTrue('closed(a, ' in m[1] or 'isDestroyed()' in m[1], (f, m[1][:120]))


if __name__ == '__main__':
    unittest.main()
