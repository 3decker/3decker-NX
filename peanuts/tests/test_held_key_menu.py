"""A button that closes an in-game menu and is held: Android sends its DOWN again and again (getRepeatCount above 0), and with the menu gone those reached the game as a
press that nothing let go. InGamePanel.menuKey and AmiiboWatch.key run as written over stand-ins. The fix is from peanuts-native #4176 (thehobbit85). Skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

JAVA = REPO / 'android/app/src/main/java/dev'


def method(path, head):
    t = (JAVA / path).read_text(encoding='utf-8')
    i = t.index(head)
    return t[i:t.index('\n    }\n', i) + 7]


MAIN = r"""
import java.util.*;
class KeyEvent {
    static final int ACTION_DOWN = 0, ACTION_UP = 1, KEYCODE_BACK = 4, KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20, KEYCODE_DPAD_LEFT = 21, KEYCODE_DPAD_RIGHT = 22, KEYCODE_DPAD_CENTER = 23,
            KEYCODE_ENTER = 66, KEYCODE_BUTTON_L1 = 102, KEYCODE_BUTTON_R1 = 103;
    final int k, a, r; KeyEvent(int k, int a, int r) { this.k = k; this.a = a; this.r = r; }
    int getKeyCode() { return k; } int getAction() { return a; } int getRepeatCount() { return r; } int getDeviceId() { return 1; }
    static boolean isGamepadButton(int k) { return k >= 96 && k <= 110; }
}
class Activity {}
class View { void requestFocusFromTouch() {} }
class SidePanel { View findFocus() { return null; } boolean isInTouchMode() { return false; } void padKey(KeyEvent e) {} }
class Rail { void step(int d) {} }
class PadPanel { static final int NONE = 0; static int ofKey(int k) { return NONE; } }
class dev { static class peanuts { static class ui { static class MenuFeel { static void select(View v) {} } } static class amiibo { static class AmiiboWatch { static boolean key(KeyEvent e) { return Amiibo.key(e); } } } } }
class Menu { boolean open; boolean isOpen() { return open; } void confirm() { open = false; } void back() { open = false; } }
class AmiiboCard { boolean gone; int keys; boolean leaving() { return gone; } void key(int w) { keys++; if (w == Amiibo.K_B) gone = true; } }
class Show { void skip() { Amiibo.show = null; } }
class Host { int[] keys(int d) { return new int[] {96, 97}; } }
class Amiibo {
    static final int K_A = 1, K_B = 2, K_LEFT = 3, K_RIGHT = 4;
    static final HashSet<Integer> taken = new HashSet<>(); static AmiiboCard card; static Show show; static Host host = new Host();
    CARD
}
public class HeldKey {
    static final HashSet<Integer> taken = new HashSet<>(); static int heldDir; static Menu menu = new Menu(); static SidePanel bottomPanel, one; static boolean bottomKeys;
    static final Map<SidePanel, Rail> rails = new HashMap<>();
    static SidePanel shownPanel(Activity a) { return null; } static SidePanel one() { return one; } static int[] keys(Activity a, int d) { return new int[] {96, 97}; }
    static void release() {} static void press(int d) {}
    MENU
    static boolean menu(int k, int a, int r) { return menuKey(null, new KeyEvent(k, a, r), true); }
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    public static void main(String[] x) {
        menu.open = true;
        check(menu(97, 0, 0) && !menu.open, "B closes the menu");
        check(menu(97, 0, 1) && menu(97, 0, 2), "B still held: not a press for the game");
        check(menu(97, 1, 0), "its release is the menu's");
        check(!menu(97, 0, 0) && !menu(97, 0, 1) && !menu(97, 1, 0), "the next press is the game's, held and let go");
        menu.open = true; menu(97, 0, 0);
        check(!menu(97, 0, 0) && !menu(97, 0, 1) && !menu(97, 1, 0), "a release that went elsewhere keeps nothing from the game");
        one = new SidePanel(); check(menu(96, 0, 0), "the menu at the right"); one = null;
        check(menu(96, 0, 1) && menu(96, 1, 0) && !menu(96, 0, 0), "the same for the menu at the right");
        menu(96, 1, 0);
        AmiiboCard c = Amiibo.card = new AmiiboCard();
        check(menu(97, 0, 0) && c.gone && menu(97, 0, 1) && menu(97, 1, 0), "B closes the card and stays the card's until it is let go");
        Amiibo.card = null; check(!menu(97, 0, 0), "then it is the game's");
        Amiibo.card = c = new AmiiboCard();
        check(!menu(97, 0, 1) && c.keys == 0 && !menu(97, 1, 0), "a button the game had when the card came stays the game's");
        System.out.println("ok");
    }
}
"""


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class HeldKey(unittest.TestCase):
    def test_a_held_button_never_reaches_the_game(self):
        src = MAIN.replace('CARD', method('peanuts/amiibo/AmiiboWatch.java', 'public static boolean key(KeyEvent e)')).replace('MENU', method('nxnative/android/InGamePanel.java', 'static boolean menuKey('))
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'HeldKey.java').write_text(src, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-d', str(d / 'c'), str(d / 'HeldKey.java')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'c'), 'HeldKey'], capture_output=True, text=True); self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


if __name__ == '__main__':
    unittest.main()
