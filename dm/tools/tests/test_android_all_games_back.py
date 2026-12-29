"""All consoles (AllGamesActivity), back from a game's page with a search and a console chosen: the page is made anew with both, and the search box draws it 150 ms later, which can
be before the first scan's games are in. That drawing found no game of the console and went back to All. The drawing's own line runs here with stand-ins; skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

S = (Path(__file__).resolve().parents[3] / 'android/app/src/main/java/dev/nxnative/android/AllGamesActivity.java').read_text(encoding='utf-8')

RUN = '''import java.util.*;
public class T {
    static class Item { String console; Item(String c) { console = c; } }
    static List<Item> items = new ArrayList<>();
    static String filter = "sw";
    static boolean scannedOnce;
    static boolean in(Item it) { return filter == null || it.console.equals(filter); }
    static void render() {
%s
    }
    public static void main(String[] a) {
        render(); System.out.print(filter);                                   // the search box, before the scan's end
        items.add(new Item("gc")); items.add(new Item("sw"));
        scannedOnce = true; render(); System.out.print(" " + filter);              // the scan's end
        items.remove(1); render(); System.out.print(" " + filter);            // its last game is gone: All
    }
}
'''


class Back(unittest.TestCase):
    def test_the_scan_says_so_before_it_draws(self):
        scan = S[S.index('    private void scan() {'):]
        self.assertRegex(scan, r'items\.addAll\(found\);\s+sortItems\(\);\s+scannedOnce = true;\s+render\(\);')
        self.assertEqual(len(re.findall(r'\bscannedOnce = true', S)), 1)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_the_console_stays(self):
        line = next(l for l in S[S.index('    private void render() {'):].splitlines() if 'filter = null' in l)
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'T.java').write_text(RUN % line, encoding='utf-8')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(Path(t, 'T.java'))], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', t, 'T'], capture_output=True, text=True)
            self.assertEqual(r.stdout, 'sw sw null', r.stderr)


if __name__ == '__main__':
    unittest.main()
