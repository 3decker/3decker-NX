"""android/app/src/main/java/dev/nxnative/android/BuildEstimate.java (3decker-NX): Home's build time, and the Quick update of a built game whose pack an
app update left behind (Library.appUpdate: its Build adopts the pack and makes only what changed). The pure parts run on the JVM against stand-ins of the
Android and app classes it names; skipped without a JDK. The wiring and the Spanish rows are read from the sources."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src/main'
SRC = APP / 'java/dev/nxnative/android/BuildEstimate.java'
LIBRARY = APP / 'java/dev/peanuts/ui/Library.java'
ES = APP / 'assets/3decker-nx/i18n/es.tsv'

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { public Context getApplicationContext() { return this; } }',
    'dev/nxnative/android/Profile.java': 'package dev.nxnative.android; final class Profile { int shaderTotal; static Profile of(String id) { return null; } }',
    'dev/nxnative/android/Pack.java': ('package dev.nxnative.android; import java.io.File; final class Pack { static String libraryProblem(File d, String id) { return null; }'
                                       ' static int deltaShaders(File d, String id) { return -1; } static File libraryOf(File d) { return null; }'
                                       ' String[] modules = {}; static Pack read(File d) throws java.io.IOException { return new Pack(); } }'),
    'dev/nxnative/android/PackCheck.java': ('package dev.nxnative.android; final class PackCheck { static Boolean code(android.content.Context c, Pack p, java.io.File game) { return null; } }'),
    'dev/peanuts/build/BuildPipeline.java': ('package dev.peanuts.build; public final class BuildPipeline { public static boolean remakeDue(android.content.Context c, java.io.File d, String id) { return false; }'
                                             ' public static int shadersIn(java.io.File d) { return 0; } }'),   # 3DECKER-NX
    'dev/peanuts/build/BuildLogShare.java': 'package dev.peanuts.build; public final class BuildLogShare { public static java.io.File dir(android.content.Context c) { return new java.io.File("."); } }',
}

CHECK = r'''package dev.nxnative.android;
public final class EstimateCheck {
    static void eq(Object a, Object b) { if (!a.equals(b)) throw new AssertionError(a + " != " + b); }
    public static void main(String[] x) {
        eq(BuildEstimate.updateShaders(30000, false, -1, true), 0);          // shaders are this app's: only the code
        eq(BuildEstimate.updateShaders(30000, true, 120, false), 120);       // the delta manifest's count
        eq(BuildEstimate.updateShaders(30000, true, -1, true), 600 + 1500);  // shader_reuse: the check sample and the share assumed changed
        eq(BuildEstimate.updateShaders(100, true, -1, true), 16 + 5);
        eq(BuildEstimate.updateShaders(30000, true, -1, false), 30000);      // another shader chain: all of them
        eq(BuildEstimate.quick(0, 30000), true);
        eq(BuildEstimate.quick(2100, 30000), true);
        eq(BuildEstimate.quick(30000, 30000), false);
        eq(BuildEstimate.text(BuildEstimate.updateSeconds(0, 8)), "under 1 min");
        eq(BuildEstimate.text(BuildEstimate.updateSeconds(2100, 8)), "under 1 min");
        eq(BuildEstimate.text(BuildEstimate.updateSeconds(0, 8) + BuildEstimate.codeSeconds(10L << 20)), "under 1 min");   // a small game's code
        eq(BuildEstimate.text(BuildEstimate.updateSeconds(0, 8) + BuildEstimate.codeSeconds(120L << 20)), "about 1 to 2 min");   // a big one's
        eq(BuildEstimate.text(BuildEstimate.updateSeconds(30000, 8)), "about 3 to 6 min");
        System.out.println("ok");
    }
}
'''


class Wiring(unittest.TestCase):
    def test_home_says_it(self):
        lib = LIBRARY.read_text(encoding='utf-8')
        self.assertIn('BuildEstimate.update(app, t.titleId, t.packDir, t.launch)', lib, 'checkPacks reads the estimate off the main thread')
        self.assertIn('() -> askAppUpdate(r)', lib, 'the cover asks')
        self.assertIn('resumeBuild(r.title)', lib)

    def test_spanish_rows(self):
        rows = dict(l.split('\t', 1) for l in ES.read_text(encoding='utf-8').splitlines() if '\t' in l)
        for en in ('Quick update', 'Update needed', 'Update', 'Play now', 'Here it takes under 1 min.', 'Here it takes about {} to {} min.',
                   'An app update changed how {} is built. Update makes only what changed and keeps the rest of your build.',
                   'Your game files and saves stay as they are.'):
            self.assertIn(en, rows)

    def test_the_question_says_the_version_stays(self):
        # a player took Quick update for the way from game update 1.0.1 to 1.0.2: it uses the .nup as it is, and only Import again puts an update in
        lib = LIBRARY.read_text(encoding='utf-8')
        en = re.search(r'UPDATE_KEEPS_VERSION = "([^"]+)";', lib).group(1)
        for part in ("does not change the game's version", 'Import again', 'NSP or XCI', 'original'):
            self.assertIn(part, en)
        self.assertIn('r.title.base.canReimport() && !GameSheet.differs(a, r.title)) what += "\\n" + UPDATE_KEEPS_VERSION;', lib, 'a line of its own, only where it is true')
        for t in sorted(ES.parent.glob('*.tsv')):
            rows = dict(l.split('\t', 1) for l in t.read_text(encoding='utf-8').splitlines() if '\t' in l)
            self.assertIn(en, rows, t.name)
            self.assertIn(rows['Import again'], rows[en], t.name + ': the button by its own name')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            files = [SRC]
            for rel, text in STUBS.items():
                f = d / 'src' / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding='utf-8', newline='')
                files.append(f)
            check = d / 'src/dev/nxnative/android/EstimateCheck.java'
            check.write_text(CHECK, encoding='utf-8', newline='')
            files.append(check)
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'classes')] + [str(f) for f in files], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.EstimateCheck'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('ok', r.stdout)


if __name__ == '__main__':
    unittest.main()
