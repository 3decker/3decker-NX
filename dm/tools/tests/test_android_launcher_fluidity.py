"""Launcher fluidity (launcher-fluidity-1222): Home's play times kept parsed (PlayTime, FileMemo), the listed games matched to scanned titles by canonical
path (Library.rows), the covers in a cache bounded by memory (IconCache, IconSize), All consoles building its rows a few at a frame (AllGamesGrid) and
decoding pictures at the tile's size (GameArt.sampled), the glass cards reusing their recording (Glass.Slab.sameShot), StrictMode in debug builds only
(NxApp), the setup bar's shimmer resting while unseen (LogoSpark.Level), and the exit watch's look and Home's list parse off the UI thread (ExitWatch.BG).
Static checks, the plain-Java parts on a JVM (skipped without a JDK) and the small Android classes compiled against android.jar (skipped without one)."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
JAVA = SRC / 'main/java'
PEA = JAVA / 'dev/peanuts'
NX = JAVA / 'dev/nxnative/android'
JT = SRC / 'jvmtest/java'


def read(p):
    return p.read_text(encoding='utf-8')


def jar():
    j = os.environ.get('ANDROID_JAR')
    if j and Path(j).exists():
        return Path(j)
    for sdk in (os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'), os.environ.get('LOCALAPPDATA') and str(Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk'),
                str(Path.home() / 'Library/Android/sdk')):
        jars = sorted(Path(sdk).glob('platforms/android-*/android.jar')) if sdk else []
        if jars:
            return jars[-1]
    return None


class PlayTimes(unittest.TestCase):
    def test_kept_parsed(self):
        p = read(PEA / 'launch/PlayTime.java')
        self.assertIn('new FileMemo<>(t -> java.util.Collections.unmodifiableMap(PlayLedger.parse(t)), 1 << 20)', p)
        self.assertIn('public static Map<String, PlayLedger.Entry> all(Context c) { return MEMO.get(file(c)); }', p)
        self.assertIn('finally { MEMO.invalidate(); }', p)   # a save from this process: read again
        self.assertNotIn('PlayLedger.parse(read(file(c)))', p)   # every reader goes through the kept copy
        self.assertIn('PlayLedger.parse(read(f))', p)   # the writer parses its own copy (it changes it)

    def test_rows_by_canonical_path(self):
        lib = read(PEA / 'ui/Library.java')
        body = lib[lib.index('    private List<Row> rows() {'):]
        body = body[:body.index('\n    }\n')]
        self.assertIn('byPath.get(canonical(e.gameDir))', body)
        self.assertNotIn('samePath(', body)
        self.assertIn('canonicalAhead(t, list);', lib)


class Covers(unittest.TestCase):
    def test_cache_not_a_static_map(self):
        lib = read(PEA / 'ui/Library.java')
        self.assertNotIn('Map<String, Bitmap> icons', lib)
        self.assertNotIn('BitmapFactory', lib)   # every cover is decoded through IconCache.decode (sampled)
        self.assertIn('IconCache.setUp(dir, Library::landed);', lib)
        self.assertIn('if (IconCache.full()) break;', lib)
        c = read(PEA / 'ui/IconCache.java')
        self.assertIn('new LruCache<String, Bitmap>(IconSize.budgetKb(Runtime.getRuntime().maxMemory()))', c)
        self.assertIn('b.getAllocationByteCount() / 1024', c)
        self.assertIn('d.inSampleSize = IconSize.sample(o.outWidth, o.outHeight, MAX_PX);', c)

    def test_users_pages_off_the_ui_thread(self):
        for f in ('users/UsersPage.java', 'users/WhoPlaysActivity.java'):
            t = read(PEA / f)
            self.assertNotIn('BitmapFactory.decodeFile', t, f)
            self.assertIn('dev.peanuts.ui.IconCache.load(', t, f)


class AllConsoles(unittest.TestCase):
    def test_rows_a_few_at_a_frame(self):
        a = read(NX / 'AllGamesActivity.java')
        self.assertIn('AllGamesGrid.firstRows(rows, getResources().getDisplayMetrics().heightPixels, scrolled,', a)
        self.assertIn('if (gone || gen != gridGen) return;', a)
        self.assertIn('grid.postOnAnimation(this);', a)
        self.assertIn('find.postDelayed(searchRender, 150);', a)   # the search debounce stays
        self.assertNotIn('decodeFile', a)

    def test_pictures_sampled(self):
        g = read(NX / 'GameArt.java')
        self.assertIn('static Bitmap sampled(File f, byte[] b, int maxPx)', g)
        pic = g[g.index('static Bitmap picture('):g.index('static Bitmap switchIcon(')]
        self.assertNotIn('BitmapFactory.decode', pic)
        self.assertIn('sampled(have, null, maxPx)', pic)
        self.assertIn('sampled(null, img, maxPx)', pic)


class GlassAndAnimations(unittest.TestCase):
    def test_glass_reuses_its_recording(self):
        g = read(PEA / 'ui/Glass.java')
        self.assertIn("if (!node.hasDisplayList() || !sameShot(theme, ox, oy, (float) f[2], (float) f[3], (float) f[4], pw, ph, f[5])) {", g)
        self.assertIn('shotTheme = null;', g)   # a failed draw records again

    def test_level_rests_unseen(self):
        s = read(PEA / 'ui/LogoSpark.java')
        self.assertIn('@Override public void onVisibilityAggregated(boolean seen) {', s)
        self.assertIn('loop.pause();', s)
        self.assertIn('loop.resume();', s)


class StrictModeDebugOnly(unittest.TestCase):
    def test_debug_only(self):
        n = read(NX / 'NxApp.java')
        self.assertRegex(n, r'if \(BuildConfig\.DEBUG && getPackageName\(\)\.equals\(Application\.getProcessName\(\)\)\)\s+android\.os\.StrictMode\.setThreadPolicy\(')
        self.assertIn('.detectDiskReads().detectDiskWrites().penaltyLog()', n)
        self.assertNotIn('penaltyDeath', n)
        self.assertEqual(len(re.findall(r'StrictMode\.set', n)), 1)


class OffTheUiThread(unittest.TestCase):
    def test_exit_watch_look(self):
        e = read(NX / 'ExitWatch.java')
        self.assertIn('static final java.util.concurrent.ExecutorService BG', e)
        self.assertIn('int look = look(a);', e)
        self.assertIn('else if (look == TELL && check(a)) UI.postDelayed(me, 2000);', e)

    def test_resume_list_parse(self):
        m = read(NX / 'MainActivity.java')
        self.assertNotIn('Game.load(this).size() != games.size()', m)
        self.assertIn('int n = Game.load(app).size();', m)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def run_test(self, srcs, test, cls):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs] + [str(test)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, cls], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_file_memo(self):
        self.run_test([PEA / 'launch/FileMemo.java'], JT / 'dev/peanuts/launch/FileMemoJvmTest.java', 'dev.peanuts.launch.FileMemoJvmTest')

    def test_icon_size(self):
        self.run_test([PEA / 'ui/IconSize.java'], JT / 'dev/peanuts/ui/IconSizeJvmTest.java', 'dev.peanuts.ui.IconSizeJvmTest')

    def test_all_games_grid(self):
        self.run_test([NX / 'AllGamesGrid.java'], JT / 'dev/nxnative/android/AllGamesGridJvmTest.java', 'dev.nxnative.android.AllGamesGridJvmTest')


@unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
class Compiles(unittest.TestCase):
    def test_android_classes(self):
        srcs = [PEA / 'ui/IconCache.java', PEA / 'ui/IconSize.java', PEA / 'launch/FileMemo.java']
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)


if __name__ == '__main__':
    unittest.main()
