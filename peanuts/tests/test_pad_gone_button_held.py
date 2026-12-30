"""A controller that went away with a button held. When a menu opens, the launcher lets go of every button the game holds; the host gives any device that sends a key a
player, so the late release connected the controller that was gone, as a player nobody plays. GameActivity.releaseGameInput runs as written, for the Switch 1 and the
Switch 2 app, over stand-ins. The fix is from peanuts-native #4179 (thehobbit85). Skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

MAIN = r"""
import java.util.*;
public class PadGone {
    static final List<String> SENT = new ArrayList<>();
    static class Native {
        static boolean key(int d, int k, boolean down) { SENT.add("key " + d + " " + k + " " + down); return true; }
        static void axes(int d, int[] a, float[] v) { SENT.add("axes " + d); }
    }
    static class Order { final Set<Integer> players = new HashSet<>(); boolean plays(int id) { return players.contains(id); } }
    static class Controls { void releaseTimed() {} }
    static class Duo { void release() {} }
    Controls controls; Duo duo; boolean input = true; Order order = new Order();
    final HashMap<Integer, HashSet<Integer>> gameKeys = new HashMap<>(); final HashMap<Integer, int[]> deviceAxes = new HashMap<>();
METHOD
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what + ": " + SENT); }
    public static void main(String[] a) {
        PadGone g = new PadGone();
        g.order.players.add(7);
        g.gameKeys.put(7, new HashSet<>(Set.of(96))); g.gameKeys.put(8, new HashSet<>(Set.of(97)));   // 8 was unplugged with B held
        g.releaseGameInput();
        check(SENT.equals(List.of("key 7 96 false")), "only the controller that is there lets go");
        check(g.gameKeys.isEmpty(), "nothing is kept for the one that went");
        System.out.println("ok");
    }
}
"""


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class PadGone(unittest.TestCase):
    def test_a_controller_that_went_is_not_connected_again(self):
        for app in ('android', 's2/android'):
            with self.subTest(app), tempfile.TemporaryDirectory() as t:
                s = (REPO / app / 'app/src/main/java/dev/nxnative/android/GameActivity.java').read_text(encoding='utf-8')
                i = s.index('    private void releaseGameInput() {')
                d = Path(t); (d / 'PadGone.java').write_text(MAIN.replace('METHOD', s[i:s.index('\n    }\n', i) + 7]), encoding='utf-8', newline='')
                r = javarun.run(['javac', '-d', str(d / 'c'), str(d / 'PadGone.java')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
                r = javarun.run(['java', '-cp', str(d / 'c'), 'PadGone'], capture_output=True, text=True); self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


if __name__ == '__main__':
    unittest.main()
