"""Console mode's Follow the TV (ScreenMode.TV), a player's wish: the game docks when a TV or monitor connects and undocks when it goes; Docked, Handheld and a
game whose mode is fixed stay as they are. The real ScreenMode and Profile run on the JVM; Android, the preferences file and the screens are stand-ins."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev'
FREE, TOUCH = '010074F013262000', '0100000000000TOUCH'   # a game with both modes, and one that needs handheld (op_mode handheld)

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { public final java.util.Map<String, Integer> kept = new java.util.HashMap<>(); }',
    'android/view/InputDevice.java': '''package android.view; public class InputDevice { public static final int SOURCE_GAMEPAD = 1025;
        public static int[] getDeviceIds() { return new int[0]; } public static InputDevice getDevice(int id) { return null; }
        public boolean isExternal() { return true; } public int getSources() { return 0; } }''',
    'dev/peanuts/Screens.java': 'package dev.peanuts; public class Screens { public static Object tv; public static Object anyTv(android.content.Context c) { return tv; } }',
    'dev/peanuts/ui/Sheet.java': '''package dev.peanuts.ui; public class Sheet { public interface Pick { void on(Sheet s, int w); } public Sheet(android.content.Context c) {}
        public Sheet setTitle(String s) { return this; } public Sheet setMessage(String s) { return this; } public Sheet setSingleChoiceItems(String[] l, int at, Pick p) { return this; }
        public Sheet setNegativeButton(String s, Object o) { return this; } public void show() {} public void dismiss() {} }''',
    'dev/peanuts/ui/Lang.java': 'package dev.peanuts.ui; public class Lang { public static String any(android.content.Context c, String s) { return s; } }',
    'dev/nxnative/android/BuildConfig.java': 'package dev.nxnative.android; class BuildConfig { static final String NX_PROFILES = "", NX_PEANUTS_HANDHELD = "%s"; }' % TOUCH,
    'dev/nxnative/android/MainActivity.java': 'package dev.nxnative.android; class MainActivity extends android.content.Context {}',
    'dev/nxnative/android/Game.java': 'package dev.nxnative.android; class Game { String titleId, name; }',
    'dev/nxnative/android/BatterySaver.java': 'package dev.nxnative.android; class BatterySaver { static boolean on(android.content.Context c, String id) { return false; } }',
    'dev/nxnative/android/Ui.java': '''package dev.nxnative.android; class Ui { static class Setting { interface Tap { void on(Object v); }
        Setting(MainActivity a, String icon, String t, Tap tap) {} Setting value(String s) { return this; } Setting note(String s) { return this; } Setting chevron(MainActivity a) { return this; } } }''',
    'dev/nxnative/android/Prefs.java': '''package dev.nxnative.android; import android.content.Context; class Prefs {
        static class File { final java.util.Map<String, Integer> m; File(java.util.Map<String, Integer> m) { this.m = m; }
            int getInt(String k, int d) { return m.getOrDefault(k, d); } boolean contains(String k) { return m.containsKey(k); } File edit() { return this; }
            File putInt(String k, int v) { m.put(k, v); return this; } File remove(String k) { m.remove(k); return this; } boolean commit() { return true; } }
        static File of(Context c) { return new File(c.kept); } static String gameKey(String k, String id) { return k + "@" + id; } static boolean lowRam(Context c) { return false; } }''',
    'dev/nxnative/android/Run.java': '''package dev.nxnative.android; import java.util.*;
        class Run { public static void main(String[] a) {
            android.content.Context c = new android.content.Context();
            for (String s : a) {
                String[] f = s.split("=");
                if (f[0].equals("all")) ScreenMode.global(c, Integer.parseInt(f[1]));
                else if (f[0].equals("tv")) dev.peanuts.Screens.tv = f[1].equals("on") ? "TV" : null;
                else if (f[0].equals("start")) { List<String> env = new ArrayList<>(); ScreenMode.env(c, f[1], env); System.out.println(env); }
                else ScreenMode.set(c, f[0], Integer.valueOf(f[1]));
            } } }''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class FollowTv(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        d = Path(cls.dir.name)
        for name, text in STUBS.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text, encoding='utf-8', newline='')
        r = javarun.run(['javac', '-d', str(d / 'c'), str(JAVA / 'nxnative/android/ScreenMode.java'), str(JAVA / 'nxnative/android/Profile.java'), *(str(d / n) for n in STUBS)],
                        capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def starts(self, *steps):
        """The host's console mode lines of each start=<title ID> step (DM_OPMODE: 1 docked, 0 handheld; none: the profile's own mode, docked for FREE)"""
        r = javarun.run(['java', '-cp', str(Path(self.dir.name) / 'c'), 'dev.nxnative.android.Run', *steps], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split('\n')[:-1]

    def test_the_tv_sets_the_mode(self):
        self.assertEqual(self.starts(FREE + '=2', 'start=' + FREE, 'tv=on', 'start=' + FREE, 'tv=off', 'start=' + FREE), ['[DM_OPMODE=0]', '[]', '[DM_OPMODE=0]'])

    def test_as_every_games_default(self):
        self.assertEqual(self.starts('all=2', 'start=' + FREE, 'tv=on', 'start=' + FREE), ['[DM_OPMODE=0]', '[]'])

    def test_other_choices_ignore_the_tv(self):
        self.assertEqual(self.starts('start=' + FREE, FREE + '=1', 'tv=on', 'start=' + FREE, FREE + '=0', 'tv=off', 'start=' + FREE), ['[]', '[DM_OPMODE=0]', '[]'])

    def test_a_fixed_game_is_left_alone(self):
        self.assertEqual(self.starts('all=2', TOUCH + '=2', 'tv=on', 'start=' + TOUCH), ['[]'])


if __name__ == '__main__':
    unittest.main()
