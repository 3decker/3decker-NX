"""3DECKER-NX: automatic save backups of Switch 2 games (s2 AutoBackup.java), by the app's own rules (dm/tools/tests/test_android_auto_backup.py): after a session, when the
save changed, the newest five of each user's save, in the folder Restore saves lists, and a failure said once. The class itself with stand-ins for Android's; and the wait
of a start that meets a backup (SaveLockWait), the same file as the app's own. Skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun  # UTF-8 javac/java and a timeout on every OS

J = Path(__file__).resolve().parents[3] / 'android/app/src/main/java/dev/nxnative/android'
ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / 'android/app/src/main'


def read(name, at=J):
    return (at / name).read_text(encoding='utf-8')


STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { public Context getApplicationContext() { return this; } public java.io.File getNoBackupFilesDir() { return new java.io.File("."); } }',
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
    'android/text/format/DateUtils.java': 'package android.text.format; public class DateUtils { public static final long MINUTE_IN_MILLIS = 60000; public static CharSequence getRelativeTimeSpanString(long a, long b, long c) { return "now"; } }',
    'android/os/Environment.java': 'package android.os; public class Environment { public static boolean all = true; public static boolean isExternalStorageManager() { return all; } }',
    'android/R.java': 'package android; public class R { public static class string { public static int ok; } }',
    'dev/nxnative/android/T.java': r"""package dev.nxnative.android;
import android.content.Context;
import java.io.File;
import java.nio.file.Files;
import java.util.List;
class Prefs { static final android.content.SharedPreferences P = new android.content.SharedPreferences(); static android.content.SharedPreferences of(Context c) { return P; } }
class S2Hooks { static java.util.function.Predicate<Context> autoBackup; static String t(Context c, String s) { return s; } }
class Game { String titleId, name; long used; Game(String t, String n, long u) { titleId = t; name = n; used = u; } }
class AppStorage { static File root(Context c) { return new File("app"); } }
class Folders { static String user = "", at = "app/saves/"; static File save(Context c, Game g) { return new File(at + g.titleId); } static File userSave(Context c, Game g) { return new File(at + g.titleId + user); } }
class SaveUi {
    static boolean access; static int k;
    static boolean exports(Context c, Game g) { return !access; }
    static boolean gameRunning(Context c, Game g) { return SaveStore.inUse(Folders.save(c, g)); }
    static File target(Context c, Game g) { return new File(access ? "Switch2" : "app", "save-backups/" + g.titleId); }
    static String stamp() { return String.format("20261228-1000%02d", k++); }
}
class Sheet { Sheet setPositiveButton(int s, Object l) { return this; } Sheet show() { T.shown++; return this; } void setCanceledOnTouchOutside(boolean b) { } }
class Ui { static Sheet explain(Context a, String t, String m, String d) { T.said = t + "|" + m + "|" + d; return new Sheet(); } }
class MainActivity extends Context { boolean gone; boolean isFinishing() { return gone; } boolean isDestroyed() { return gone; } boolean hasWindowFocus() { return true; } void runOnUiThread(Runnable r) { r.run(); } }
class T {
    static volatile int shown; static String said;
    static void yes(boolean b, String s) { if (!b) throw new AssertionError(s); }
    static int count(String d) { return SaveStore.list(new File(d)).size(); }
    static long clock = System.currentTimeMillis();
    static void write(File f, String s) throws Exception { f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes()); f.setLastModified(clock += 60000); }
    static void session(MainActivity a, List<Game> all) throws Exception { AutoBackup.afterSession(a, all); for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("auto-backup")) t.join(); }
    public static void main(String[] x) throws Exception {
        MainActivity a = new MainActivity(); Game g = new Game("0400", "A game", 5), h = new Game("0500", "Another", 3), never = new Game("0600", "Never", 0); List<Game> all = List.of(h, g, never);
        File slot = new File("app/saves/0400/slot"); String app = "app/save-backups/0400", shared = "Switch2/save-backups/0400";
        write(slot, "one"); write(new File("app/saves/0400_device/d"), "device"); write(new File("app/saves/0500/slot"), "other");
        session(a, all); yes(count(app) == 0, "none without the app around it");
        S2Hooks.autoBackup = c -> Boolean.TRUE.equals(Prefs.P.m.getOrDefault("on", true));
        Prefs.P.m.put("on", false); session(a, all); yes(count(app) == 0, "none with the switch off"); Prefs.P.m.put("on", true);
        // the game played last, once a session, with its device save; into the app's own folder without All files access
        session(a, all); yes(count(app) == 1 && count("app/save-backups/0500") == 0 && SaveStore.list(new File(app)).get(0).device, "the session's save");
        yes(AutoBackup.lines(a, g).contains("Last automatic backup: now") && AutoBackup.lines(a, g).contains("inside the app") && AutoBackup.lines(a, never).contains("inside the app") && !AutoBackup.lines(a, never).contains("Last"), "the Saves tab says so");
        write(slot, "two"); session(a, all); yes(count(app) == 1, "that session was looked at"); g.used = 6; session(a, all); yes(count(app) == 2, "the next one");
        slot.setLastModified(1000); new File("app/saves/0400_device/d").setLastModified(1000);
        g.used = 7; session(a, all); yes(count(app) == 2 && Prefs.P.getLong("auto_backup_session_0400", 0) == 7, "an unchanged save is not copied again");
        write(new File("app/saves/0400_device/d"), "device 2"); yes(AutoBackup.backup(a, g) && count(app) == 3, "a change of the device save only");
        // two games played with no Home between them: both, the older one not while it runs again (then the next time); one from before the first time never
        int other = count("app/save-backups/0500"); never.used = 1; write(new File("app/saves/0600/slot"), "old"); write(new File("app/saves/0500/slot"), "other 2"); h.used = 8; g.used = 9; write(slot, "both");
        try (SaveStore.Lock l = SaveStore.tryLock(Folders.save(a, h))) { session(a, all); } yes(count("app/save-backups/0500") == other, "the older one runs: not copied");
        yes(count(app) == 4 && Prefs.P.getLong("auto_backup_session_0500", 0) == 0, "the newest is, and the older one's session stays");
        session(a, all); yes(count("app/save-backups/0500") == other + 1 && Prefs.P.getLong("auto_backup_session_0500", 0) == 8 && count(app) == 4, "the older one too");
        session(a, all); yes(count("app/save-backups/0500") == other + 1 && count("app/save-backups/0600") == 0, "once, and not the one from long ago");
        write(new File("app/saves/0500/slot"), "other 3"); write(slot, "both 2"); h.used = 10; g.used = 11; session(a, all); yes(count("app/save-backups/0500") == other + 2 && count(app) == 5, "both in one go");
        for (int i = 0; i < 2; i++) { File last = SaveStore.list(new File(app)).get(0).dir; SaveStore.deleteTree(last); new File(last.getPath() + SaveStore.MANIFEST).delete(); } never.used = 0;
        // while the game holds its save (its own folder's lock, whichever user plays) nothing is copied, and the session is looked at again
        write(slot, "three"); try (SaveStore.Lock l = SaveStore.tryLock(Folders.save(a, g))) { yes(!AutoBackup.backup(a, g), "in use"); Folders.user = "_user_7"; write(new File("app/saves/0400_user_7/slot"), "seven"); yes(!AutoBackup.backup(a, g), "and for another user"); }
        yes(count(app) == 3 && AutoBackup.failed(a, "0400") == null, "nothing copied, no failure");
        // another user's save has five of its own; the player's copies, a restore's and an update's stay
        yes(AutoBackup.backup(a, g) && count(app) == 4 && !SaveStore.inUse(Folders.save(a, g)), "the other user's save, and the lock given back"); Folders.user = "";
        File save = Folders.save(a, g), bk = new File(app); SaveStore.backup(save, bk, "20200101-000000"); SaveStore.backup(save, bk, "20200102-000000" + SaveStore.BEFORE_RESTORE); SaveStore.backup(save, bk, "20200103-000000-before-update");
        for (int i = 0; i < 8; i++) { write(slot, "n" + i); yes(AutoBackup.backup(a, g), "backed up"); }
        yes(count(app) == AutoBackup.KEEP + 1 + 3 && new File(app, "20200101-000000/main/slot").isFile() && new File(app, "20200103-000000-before-update").isDirectory(), "only old automatic ones go: " + count(app));
        for (String f : bk.list()) yes(!f.endsWith(SaveStore.MANIFEST) || new File(bk, f.replace(SaveStore.MANIFEST, "")).isDirectory(), "no manifest left alone");
        // a copy is a backup as any other: restored, the save is as it was
        SaveStore.Backup b = SaveStore.list(bk).get(0); write(slot, "lost"); boolean win = File.separatorChar == '\\'; if (win) write(slot, "n7"); else SaveStore.restore(b.dir, save, bk, "20270101-000000");   // (a rename onto a file there is refused on Windows)
        yes(new String(Files.readAllBytes(slot.toPath())).equals("n7") && b.name.endsWith("-auto"), "restored");
        // the access allowed: the shared folder from now on; two at the same second are both kept
        SaveUi.access = true; write(slot, "shared"); yes(AutoBackup.backup(a, g) && count(shared) == 1 && !AutoBackup.lines(a, g).contains("inside"), "to the shared folder");
        SaveUi.k--; write(slot, "again"); yes(AutoBackup.backup(a, g) && count(shared) == 2, "never written over"); SaveUi.access = false;
        // one that fails: said once, kept for the Saves tab and Settings until one works
        File aside = new File("aside"); yes(bk.renameTo(aside), "set up"); Files.write(bk.toPath(), new byte[1]); write(slot, "late"); int n = shown;
        g.used = 12; session(a, all); yes(shown == n + 1 && said.startsWith("No automatic backup made|The save of A game could not") && said.contains("Copies go to: ") && said.contains("save-backups"), "said: " + said);
        yes(Prefs.P.getString(AutoBackup.TROUBLE, "").equals("A game") && AutoBackup.lines(a, g).contains("did not work"), "and kept");
        yes(!AutoBackup.say(a, all) && AutoBackup.backup(a, g) && !AutoBackup.say(a, all) && shown == n + 1, "once");
        yes(bk.delete() && aside.renameTo(bk) && AutoBackup.backup(a, g) && !AutoBackup.say(a, all) && Prefs.P.getString(AutoBackup.TROUBLE, "?").isEmpty(), "it works again");
        yes(AutoBackup.backup(a, never) && AutoBackup.failed(a, "0600") == null, "no save yet: no failure");
        // the save folder out of the app's reach: the session stays, said once, its copy when the folder can be read again
        Game u = new Game("0700", "Far", 20); List<Game> far = List.of(u); Folders.at = "sd/saves/"; write(new File("sd/saves/0700/slot"), "1"); n = shown; android.os.Environment.all = false;
        session(a, far); session(a, far); yes(shown == n + 1 && said.contains("cannot reach the folder with the save of Far") && said.contains("The save is in: ") && !said.contains("cannot be read") && count("app/save-backups/0700") == 0, "said once: " + said);
        android.os.Environment.all = true; session(a, far); yes(count("app/save-backups/0700") == 1 && AutoBackup.failed(a, "0700") == null && shown == n + 1, "the access back: its copy"); Folders.at = "app/saves/";
        yes(AutoBackup.fill("a {} b", "X").equals("a X b") && AutoBackup.fill("\u0627 {}", "X").equals("\u0627 \u2068X\u2069"), "filled");
        System.out.println("ok");
    }
}""",
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Run(unittest.TestCase):
    def test_run(self):
        with tempfile.TemporaryDirectory(prefix='autobackup_') as t:
            for name, code in STUBS.items():
                Path(t, 's', name).parent.mkdir(parents=True, exist_ok=True)
                Path(t, 's', name).write_text(code, encoding='utf-8', newline='')
            Path(t, 'run').mkdir()
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), *(str(Path(t, 's', n)) for n in STUBS), str(J / 'AutoBackup.java'), str(J / 'SaveStore.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.T'], capture_output=True, text=True, cwd=str(Path(t, 'run')))
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])


LIST = """package dev.nxnative.android;
import android.content.Context;
import java.util.ArrayList;
import java.util.List;
class Game {
    final String titleId, name, gameDir, packDir; final long used;
    Game(String t, String n, String g, String p) { this(t, n, g, p, 0); }
    Game(String t, String n, String g, String p, long u) { titleId = t; name = n; gameDir = g; packDir = p; used = u; }
    static List<Game> list = new ArrayList<>();
    static List<Game> load(Context c) { return new ArrayList<>(list); }
    static void save(Context c, List<Game> l) { list = l; }
    @TOUCH@
    static String played() { String s = ""; for (Game g : list) if (g.used > 0) s += g.packDir + " "; list.replaceAll(g -> new Game(g.titleId, g.name, g.gameDir, g.packDir)); return s; }
    public static void main(String[] a) {
        list.add(new Game("A", "a", "/g/a", "/p/a")); list.add(new Game("B", "b", "/g/b", "/p/b")); list.add(new Game("B", "b", "/g/b", "/p/b2"));
        touch(null, new Game("A", "a", "/g/a", "/p/a")); System.out.println(played());
        touch(null, new Game("A1", "a - Nintendo Switch 2 Edition", "/g/a", "/p/a1")); System.out.println(played());
        touch(null, new Game("B", "b", "/g/b", "/p/b2")); System.out.println(played());
        touch(null, new Game("C", "c", "/g/c", "/p/c")); System.out.println(played());
    }
}"""


class PlayedLast(unittest.TestCase):
    """The session's game is the one played last (Game.used), so every way to start a game notes it (Game.touch), before its screen opens"""
    def body(self, name, start):
        s = read(name); a = s.index(start)
        return s[a:s.index('\n    }\n', a)]

    def test_there_is_no_other_start(self):   # a new one gets its Game.touch and a test here
        starts = sorted(f.name for f in J.parents[4].rglob('*.java') if re.search(r'new Intent\([^;]*?, GameActivity\.class\)', f.read_text(encoding='utf-8')))
        self.assertEqual(starts, ['FrontendLaunch.java', 'GameReturn.java', 'MainActivity.java', 'ProgramLaunch.java'])
        for name, n in (('MainActivity.java', 1), ('FrontendLaunch.java', 1), ('GameReturn.java', 1), ('ProgramLaunch.java', 1)):
            self.assertEqual(len(re.findall(r', GameActivity\.class\)', read(name))), n, name)

    def test_homes_play(self):
        b = self.body('MainActivity.java', 'private void start(Game g, Game artCard) {')
        self.assertLess(b.index('Game.touch(this, g);'), b.index('startActivity('))

    def test_a_frontends_file(self):
        b = self.body('FrontendLaunch.java', 'private void play(Game g) {')
        self.assertLess(b.index('Game.touch(this, g);'), b.index('GameActivity.class'))
        self.assertLess(b.index('home(new File(g.gameDir)); return;'), b.index('Game.touch(this, g);'))   # Home asks first and starts it: noted there

    def test_another_program_of_the_game(self):   # noted for the card of the same game file
        b = self.body('ProgramLaunch.java', 'private void play(String id, String name, File game, File pack) {')
        self.assertLess(b.index('Game.touch(this, new Game('), b.index('startActivity('))

    def test_a_home_screen_shortcut(self):
        self.assertIn('setClassName(c, FrontendLaunch.class.getName())', self.body('Shortcuts.java', 'static Intent intent('))

    def test_the_apps_all_consoles_and_shortcuts(self):
        self.assertIn('"dev.nxnative.android.s2.FrontendLaunch"', read('AllGamesActivity.java', APP / 'java/dev/nxnative/android'))
        self.assertIn('handOn(game.start(this)', read('ShortcutLaunch.java', APP / 'java/dev/nxnative/android'))

    def test_back_to_the_running_game(self):   # not a new session: only a game whose process lives, noted at its start
        b = self.body('GameReturn.java', 'static boolean back(')
        self.assertLess(b.index('if (pid <= 0 || !ExitWatch.alive(home, pid)) return false;'), b.index('GameActivity.class'))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_the_entry_noted(self):   # the card's own; its Switch 2 Edition's start notes the card; of two packs only the one played
        with tempfile.TemporaryDirectory(prefix='touch_') as t:
            for name, code in (('android/content/Context.java', STUBS['android/content/Context.java']), ('Game.java', LIST.replace('@TOUCH@', self.body('Game.java', 'static void touch(') + '\n    }'))):
                Path(t, name).parent.mkdir(parents=True, exist_ok=True); Path(t, name).write_text(code, encoding='utf-8')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(Path(t, 'android/content/Context.java')), str(Path(t, 'Game.java'))], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.Game'], capture_output=True, text=True)
            self.assertEqual([l.strip() for l in r.stdout.splitlines()], ['/p/a', '/p/a', '/p/b2', ''], r.stderr[-3000:])


class Source(unittest.TestCase):
    def test_a_start_that_waits_gives_the_picked_file_back(self):   # start() runs again after the wait and opens the .nup again: without this each wait left one open
        for at in (J, APP / 'java/dev/nxnative/android'):
            s = read('GameActivity.java', at)
            self.assertEqual(s.count('PickedNup.detachedFd('), 1)
            opened, used = s.index('PickedNup.detachedFd('), s.index('File aoc = aocLinks(')
            self.assertEqual(re.findall(r'[^;{}]*;[^;{}]*\breturn;', s[opened:used]), [' PickedNup.giveBack(nupFd); if (waitForSave(e.save, name)) return;'])   # the one way out of start() between them
            self.assertIn('static void giveBack(int fd) throws IOException { if (fd >= 0) ParcelFileDescriptor.adoptFd(fd).close(); }', read('PickedNup.java', at))

    def test_a_copy_is_not_said_to_be_the_game_running(self):   # they hold the same lock (SaveStore.heldHere tells them apart: LauncherJvmTest); in both halves of the app
        for at in (J, APP / 'java/dev/nxnative/android'):
            s = read('SaveUi.java', at)
            self.assertIn('File save = Folders.save(c, g); return !SaveStore.heldHere(save) && SaveStore.inUse(save); }', s)
            self.assertIn('return busy(g.titleId) || SaveStore.heldHere(Folders.save(c, g)); }', s)
            ready = s[s.index('boolean ready(MainActivity a, Game g, String what)'):]
            self.assertLess(ready.index('if (copying(a, g)) { a.error('), ready.index('if (gameRunning(a, g)) { a.error('))
        self.assertIn('if (copying(a, g)) { a.error(Tx.s(R.string.err_save_still_working, g.name));', read('SaveUi.java'))
        said = 'A save backup or restore of {} is still working.'   # a dialog's text gets the app's row where the module has no language of its own (Lang.watch), Thai
        self.assertIn(said.replace('{}', '%1$s'), (J.parents[4] / 'main/res/values/strings.xml').read_text(encoding='utf-8'))
        self.assertIn('"' + said.replace('{}', '" + g.name + "') + '"', read('SaveUi.java', APP / 'java/dev/nxnative/android'))
        for lang in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar'):
            self.assertIn('\n' + said + '\t', (APP / f'assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8'), lang)

    def test_the_same_rules_as_the_apps_own(self):
        a, b = read('AutoBackup.java'), read('AutoBackup.java', APP / 'java/dev/nxnative/android')
        for line in ('static final int KEEP = 5;', 'static final String SUFFIX = "-auto";', 'static final int WAIT_S = 60;'):
            self.assertIn(line, a); self.assertIn(line, b)

    def test_its_folder_is_listed_by_restore_saves(self):
        s = read('SaveUi.java')
        self.assertIn('static File target(Context c, Game g) { return exports(c, g) ? appBackups(c, g) : backups(g); }', s)
        self.assertIn('l.addAll(SaveStore.list(backups(g)))', s)
        self.assertIn('l.addAll(SaveStore.list(appBackups(a, g)))', s)

    def test_its_words_are_in_every_table(self):
        code = read('AutoBackup.java').replace('"\n                + "', '')
        said = re.findall(r'S2Hooks\.t\(\w+, "([^"]+)"', code) + re.findall(r'waitForSave.*?S2Hooks\.t\(this, "([^"]+)"', read('GameActivity.java'), re.S)[:1]
        self.assertGreaterEqual(len(said), 7)
        for lang in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar'):
            rows = {l.split('\t')[0] for l in (APP / f'assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines()}
            for s in said:
                with self.subTest(lang=lang, text=s): self.assertIn(s, rows)

    def test_the_app_gives_its_switch(self):
        self.assertIn('getField("autoBackup").set(null, auto)', read('S2.java', APP / 'java/dev/nxnative/android'))
        self.assertIn('Predicate<Context> autoBackup;', read('S2Hooks.java'))
        self.assertIn('getString("auto_backup_trouble", "")', read('S2.java', APP / 'java/dev/nxnative/android'))   # AutoBackup.TROUBLE, in the module's settings file

    def test_a_start_waits_as_the_apps_own(self):
        body = lambda s: s[s.index('final class SaveLockWait'):]
        self.assertEqual(body(read('SaveLockWait.java')), body(read('SaveLockWait.java', APP / 'java/dev/nxnative/android')))
        self.assertIn('catch (SaveBusy e) { PickedNup.giveBack(nupFd); if (waitForSave(e.save, name)) return; throw e; }', read('GameActivity.java'))


if __name__ == '__main__':
    unittest.main()
