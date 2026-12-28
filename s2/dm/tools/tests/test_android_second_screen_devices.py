"""3DECKER-NX: the lower-screen page on every handheld with a second screen of its own (ThorLowerScreen, S2Hooks.secondScreen / secondBelow). The AYN Thor keeps its own
rule (the display named Screen-2); on another device the app says which display it is; a device with one screen, or only a TV, has none. Runs the real methods against a
small stand-in of Android's displays. Skipped without a JDK."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class SecondScreenDevices(unittest.TestCase):
    def test_which_display(self):
        t = (JAVA / 'ThorLowerScreen.java').read_text(encoding='utf-8')
        names = t[t.index('    private static final String MODEL'):t.index('    private static final String TOP')]
        rules = t[t.index("    /** 3DECKER-NX: the lower screen's settings are for this device"):t.index('    /**\n     * onCreate (a new start)')]
        where = t[t.index('    static Display presentationDisplay('):t.index('    static void showFor(')]
        code = '''
import java.util.*;
class Display { static final int DEFAULT_DISPLAY = 0; final int id; final String name; Display(int id, String name) { this.id = id; this.name = name; } int getDisplayId() { return id; } String getName() { return name; } }
class DisplayManager { static final String DISPLAY_CATEGORY_PRESENTATION = "p"; static List<Display> all = new ArrayList<>(); Display[] getDisplays(String c) { return all.stream().filter(d -> d.id != 0).toArray(Display[]::new); } }
class Context { @SuppressWarnings("unchecked") <T> T getSystemService(Class<T> c) { return (T) new DisplayManager(); } }
class Activity extends Context { Display at; Display getDisplay() { return at; } }
class Build { static String MODEL; }
class S2Hooks { static java.util.function.Function<Context, Display> secondScreen; static java.util.function.Predicate<Context> secondBelow; }
public class Devices {
NAMES
RULES
WHERE
    static void check(boolean b, String what) { if (!b) throw new AssertionError(what); }
    static Activity on(Display d) { Activity a = new Activity(); a.at = d; return a; }
    public static void main(String[] x) {
        Display top = new Display(0, "Built-in Screen"), low = new Display(2, "Built-in Screen"), thor = new Display(4, "Screen-2"), tv = new Display(5, "HDMI Screen");
        Build.MODEL = "AYN Thor"; DisplayManager.all = List.of(top, tv, thor);
        check(presentationDisplay(on(top)) == thor && here(on(top)) && onLowerScreen(on(thor)) && !onLowerScreen(on(tv)) && !onLowerScreen(on(top)) && onPageScreen(on(thor)), "the Thor, without the app's word");
        S2Hooks.secondScreen = c -> tv; S2Hooks.secondBelow = c -> true;
        check(presentationDisplay(on(top)) == thor && !onLowerScreen(on(tv)), "the Thor keeps its own rule");
        Build.MODEL = "Pocket DS"; DisplayManager.all = List.of(top, low, tv);
        S2Hooks.secondScreen = c -> low;
        check(presentationDisplay(on(top)) == low && here(on(top)) && !supported(), "two screens of the same name: the app says which");
        check(onLowerScreen(on(low)) && onPageScreen(on(low)) && !onLowerScreen(on(top)) && !onLowerScreen(on(tv)), "a game started below goes to the top");
        S2Hooks.secondBelow = c -> false;
        check(presentationDisplay(on(top)) == low && onPageScreen(on(low)) && !onLowerScreen(on(low)), "a screen that clips on above: the page goes there, a game put there stays");
        Build.MODEL = "Pixel 8"; S2Hooks.secondScreen = c -> null; S2Hooks.secondBelow = c -> true;
        check(presentationDisplay(on(top)) == null && !here(on(top)) && !onLowerScreen(on(tv)) && !onPageScreen(on(tv)), "one screen, or only a TV: nothing");
        S2Hooks.secondScreen = null; S2Hooks.secondBelow = null;
        check(!here(on(top)) && !onLowerScreen(on(low)), "Asterwake's own build");
        System.out.println("ok");
    }
}
'''.replace('NAMES', names).replace('RULES', rules).replace('WHERE', where).replace('android.content.Context', 'Context')
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'Devices.java'
            f.write_text(code, encoding='utf-8')
            r = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', tmp, str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(['java', '-cp', tmp, 'Devices'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stderr)


if __name__ == '__main__':
    unittest.main()
