"""3DECKER-NX (issue #139): a Switch 2 game in the folders of Settings › Library was left out without a word, so a player added the same folder three times. Home's
"N files not shown" sheet lists it and says where it goes, unless the Switch 2 section took it (2.1.8; dm/tools/tests/test_android_switch2_folder.py). LibraryScanner.switch2 and switch2Waiting are cut out of the source and run on the JVM (skipped
without a JDK); the source check says the scan asks them, and that the sentence is translated."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

MAIN = REPO / 'android/app/src/main'
SCANNER = MAIN / 'java/dev/peanuts/ui/LibraryScanner.java'

RUN = r'''
import java.io.File; import java.util.*;
public class Waiting {
    static final int BASE = 0, UPDATE = 1;
    static class Source { final File file; final int kind; final String appId; Source(String f, int k, String id) { file = new File(f); kind = k; appId = id; } }
@CUT@
    static void say(String what, List<File> l) { List<String> n = new ArrayList<>(); for (File f : l) n.add(f.getName()); System.out.println(what + " " + n); }
    public static void main(String[] a) {
        List<Source> s = Arrays.asList(new Source("One.nsp", BASE, "0100000000010000"), new Source("Two.nup", BASE, "0400000000020000"), new Source("Two.nup", UPDATE, "0400000000020000"),
                new Source("Three.nup", BASE, "040000000003c000"), new Source("Three.nup", BASE, "040000000003c001"), new Source("Two upd.nup", UPDATE, "0400000000020000"));
        say("none listed", switch2Waiting(s, new HashSet<>()));
        say("one listed", switch2Waiting(s, new HashSet<>(Arrays.asList("0400000000020000"))));
        say("lower case", switch2Waiting(s, new HashSet<>(Arrays.asList("0400000000020000", "040000000003C000", "040000000003C001"))));
        say("no section", switch2Waiting(s, null));
    }
}
'''


def method(src, head):
    at = src.index(head)
    line = src[at:src.index('\n', at)]
    return line if line.rstrip().endswith('}') else src[at:src.index('\n    }\n', at) + 7]


class Waiting(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_listed(self):
        src = SCANNER.read_text(encoding='utf-8')
        cut = '\n'.join(method(src, h) for h in ('    static boolean switch2(', '    static List<File> switch2Waiting('))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'Waiting.java').write_text(RUN.replace('@CUT@', cut), encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, str(Path(d) / 'Waiting.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'Waiting'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split('\n')[:4], ['none listed [Two.nup, Three.nup]', 'one listed [Three.nup]', 'lower case []', 'no section []'])

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_no_silent_drop(self):
        """The scan's own lines: every file it leaves out of the library has a line in "not shown". Before #139 the Switch 2 game had none (the list was empty)."""
        src = SCANNER.read_text(encoding='utf-8')
        self.assertIn('if (switch2(s.appId)) continue;', src[src.index('Map<String, Title> group('):], 'a Switch 2 game is no title of the library')
        scan = src[src.index('    List<Title> scan() {'):]
        lines = scan[scan.index('        Set<String> orphan'):scan.index('        notShown = ')].replace('dev.nxnative.android.GamePagePort.switch2Listed(ctx)', 'new HashSet<String>()').replace(
            'dev.nxnative.android.GamePagePort.switch2Found(ctx, x)', 'section(x)')
        cut = '\n'.join(method(src, h) for h in ('    static boolean switch2(', '    static List<File> switch2Waiting(', '    static List<File> switch2Added('))
        run = RUN[:RUN.index('    static void say(')].replace('@CUT@', cut) + '''
    static final String NOT_NO_BASE = "no base", NOT_SWITCH2 = "switch 2";
    static boolean switch2New;
    static List<String> section(List<String[]> games) { List<String> left = new ArrayList<>(); for (String[] g : games) if (!g[1].endsWith("40000")) left.add(g[0]); return left; }   // it takes one of the two
    public static void main(String[] a) {
        List<Source> sources = Arrays.asList(new Source("One.nsp", BASE, "0100000000010000"), new Source("Two.nsp", BASE, "0400000000020000"), new Source("Taken.nup", BASE, "0400000000040000"), new Source("Lost.nsp", UPDATE, "0100000000030000"));
        Map<String, Object> titles = new HashMap<>();
        for (Source s : sources) if (s.kind == BASE && !switch2(s.appId)) titles.put(s.appId, s);
        List<String[]> skipped = new ArrayList<>();
''' + lines + '''
        for (String[] x : skipped) System.out.println(x[0] + ": " + x[1]);
        System.out.println("home reads again: " + switch2New);
    }
}
'''
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'Waiting.java').write_text(run, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, str(Path(d) / 'Waiting.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'Waiting'], capture_output=True, text=True)
            self.assertEqual(r.stdout.splitlines(), ['Lost.nsp: no base', 'Two.nsp: switch 2', 'home reads again: true'], r.stderr)

    def test_the_scan_says_it(self):
        src = SCANNER.read_text(encoding='utf-8')
        scan = src[src.index('    List<Title> scan() {'):]
        at = scan.index('switch2Waiting(sources, dev.nxnative.android.GamePagePort.switch2Listed(ctx))')
        self.assertLess(at, scan.index('notShown = '), 'before the sheet takes the list')
        text = re.search(r'NOT_SWITCH2 = "([^"]+)"', src).group(1)
        for t in sorted((MAIN / 'assets/3decker-nx/i18n').glob('*.tsv')): self.assertIn('\n' + text + '\t', t.read_text(encoding='utf-8'), t.name)


if __name__ == '__main__':
    unittest.main()
