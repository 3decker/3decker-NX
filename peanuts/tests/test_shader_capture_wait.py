"""The build's wait for a capture start (RuntimeShaders.capture, "Finishing graphics setup"): the method itself, run on the JVM against a phone made of a clock and
one ":game" process. #3400: the game's side gave its reason and ended 0.85 s after its start, before the first look a second in; the build waited 30 s for a
start that was over, and said only "could not start the game". 3DECKER-NX: from Peanuts Native #3697 (thehobbit85, GPL-3.0)."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / 'dm/tools/tests'))
import javarun   # noqa: E402
BUILD = ROOT / 'android/app/src/main/java/dev/peanuts/build'


def cut(source, start, end):
    return source[source.index(start):source.index(end)]


HARNESS = r'''
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
class BC { static final String VERSION_NAME = "2.1.6"; }
public class CaptureWaitTest {
    static final String TAG = "t";
    static final long START_MS = 30_000;
    // the phone: a clock, and a ":game" process that lives from starts to ends (ms after its start) and writes files on the way
    static long now, starts, ends, shaderAt; static String reason; static File dir; static boolean started, killed; static int first;
    static final class SystemClock { static long elapsedRealtime() { return now; } static void sleep(long ms) { long to = now + ms; while (now < to) { now += 50; tick(); } } }
    static void tick() {
        if (!started || killed) return;
        try {
            if (now >= shaderAt) for (int i = 0; i < 2; i++) Files.write(new File(dir, i + ".glslc").toPath(), new byte[1]);
            if (reason != null && now >= ends) { ShaderCapture.failure(dir, reason); reason = null; }
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    static boolean gameAlive() { return started && !killed && now >= starts && now < ends; }
    static boolean ended(long from) { return started && now >= ends; }   // Android's record of it
    static void endGame() { killed = true; }
    static final class Log { static void w(String t, String m) { said.add(m); } static void i(String t, String m) { said.add(m); } }
    static List<String> said = new ArrayList<>();
    static final class Intent {}
    static final class Ctx { void startActivity(Intent i) { started = true; } }
    static Ctx c = new Ctx();
    static final class Prepare { static final String RETRY_SHARE = "RETRY"; interface Progress { void on(int pct, String detail); } }
    static String captureKeys(Ctx c, String id) { return ""; }
    static int enough = 2; static boolean settle;
    static final class RuntimeShaderMap {
        MAP
    }
    static final class ShaderCapture {
        static Intent intent(Ctx c, String t, File g, File p, File d, File s, String k) { return new Intent(); }
        static void failure(File d, String why) throws IOException { Files.write(error(d).toPath(), why.getBytes(StandardCharsets.UTF_8)); }
        WORDS
    }
    static int inPack(File p) { return 9; }
    // 3DECKER-NX: the app's screen: in front until leaves, again from back on
    static long leaves, back; static boolean others; static String told;
    static boolean inFront() { return now < leaves || now >= back; }
    static boolean othersWait() { return others; }
    static boolean notOpened, away;
    FRONT
    CAPTURED
    CAPTURE
    static String run(long s, long e, long shaders, String why) throws Exception {
        dir = Files.createTempDirectory("cw").toFile(); File work = new File(dir, "work"); dir = new File(work, "glslc_capture");
        now = 1000; starts = now + s; ends = now + e; shaderAt = now + shaders; reason = why; started = killed = false; said.clear();
        for (int i = 0; i < first; i++) { dir.mkdirs(); Files.write(new File(dir, "old" + i + ".glslc").toPath(), new byte[1]); }
        long t0 = now; String r; told = null;
        try { r = String.valueOf(new CaptureWaitTest().capture("0100", work, new File("g"), new File("p"), enough, settle, (p, d) -> { if (d.contains("open the app")) told = d; }, () -> false)); }
        catch (IOException x) { r = x.getMessage(); }
        if (started && !killed) throw new AssertionError("the game's process is always ended");
        how = RuntimeShaderMap.Start.read(new File(work, "capture-start.tsv")).end;
        return (now - t0) / 1000 + " s: " + r;
    }
    static String how;
    static void is(String got, String want) { if (!got.equals(want)) throw new AssertionError("got  " + got + "\nwant " + want); }
    public static void main(String[] a) throws Exception {
        final long NEVER = Long.MAX_VALUE / 4;
        is(run(100, NEVER, 20_000, null), "20 s: true");   // the shaders come
        is(run(100, 850, NEVER, "why it stopped"), "1 s: Finishing graphics setup stopped. RETRY\nwhy it stopped");   // #3400: over before the first look, with its reason
        String notReady = ShaderCapture.notReady("Missing: Placed memory maps, Swapchain", true, "[readiness] 0100: FAIL");
        is(run(100, 850, NEVER, notReady), "1 s: This phone is not ready for the game, so its graphics setup cannot finish. Missing: Placed memory maps, Swapchain."
                + " Another GPU driver may have it: pick one in Settings › GPU driver, then tap Retry.\n[readiness] 0100: FAIL");
        is(ShaderCapture.notReady("Missing: Swapchain", false, "x"), "This phone is not ready for the game, so its graphics setup cannot finish. Missing: Swapchain.\nx");
        is(run(100, 850, NEVER, null), "1 s: false");   // a crash as short, without a reason: the end is seen, the caller says that it stopped before it got any
        is(run(5_000, 9_000, NEVER, null), "9 s: false");   // a start that takes its time, then ends
        is(run(NEVER, NEVER, NEVER, null), "31 s: false");   // no process at all: the caller keeps the pack (#7938)
        if (!notOpened || away || told != null) throw new AssertionError("not opened, with the app in front");
        is(run(100, 850, NEVER, null), "1 s: false"); if (notOpened) throw new AssertionError("a game that opened and ended");
        // 3DECKER-NX: another app is in front: the start waits for the player, and Android is not asked before
        back = 601_000; is(run(100, NEVER, 620_000, null), "620 s: true"); if (notOpened || told == null) throw new AssertionError("waited: " + told);
        back = NEVER; is(run(100, NEVER, 20_000, null), "1800 s: false"); if (!notOpened || !away || started) throw new AssertionError("nobody came");
        others = true; is(run(100, NEVER, 20_000, null), "120 s: false"); if (!away || started) throw new AssertionError("other games wait"); others = false;
        back = 0;
        is(run(100, NEVER, NEVER, null), "151 s: false");   // it runs and compiles nothing
        settle = true; enough = 5;
        is(run(100, NEVER, 20_000, null), "50 s: false");   // two of the author's five, then none for 30 s: the start is over
        // 3DECKER-NX: how it ended is written down: by itself, cut, or its time
        is(how, "quiet");
        settle = false; enough = 2; run(100, NEVER, 20_000, null); is(how, "enough");
        enough = 9; run(100, NEVER, 20_000, null); is(how, "limit");
        run(100, 40_000, 20_000, null); is(how, "cut");
        run(100, 850, NEVER, "why"); is(how, "cut"); if (RuntimeShaderMap.Start.read(new File(dir.getParentFile(), "capture-start.tsv")).closed != 0) throw new AssertionError("a reason is not a close"); run(NEVER, NEVER, NEVER, null); is(how, "cut");
        // 3DECKER-NX: a game whose every program is kept (A.O.T. 2): no number of files and no pause ends its start, only its time
        enough = ALL;
        is(run(100, NEVER, 20_000, null), "151 s: true"); is(how, "limit");
        is(run(100, 40_000, 20_000, null), "40 s: false"); is(how, "cut");   // the game ended 20 s after its last one
        // 3DECKER-NX: how often the game closed by itself at the same number of files; a start the build stopped is none of those
        Path rec = new File(dir.getParentFile(), "capture-start.tsv").toPath(); File w = dir.getParentFile();
        for (int i = 1; i <= 2; i++) {
            now = 1000; starts = 1100; ends = 41_000; shaderAt = 21_000; started = killed = false; final int k = i;
            new CaptureWaitTest().capture("0100", w, new File("g"), new File("p"), enough, settle, (p, d) -> {}, () -> false);
            if (RuntimeShaderMap.Start.read(rec.toFile()).closed != k + 1 || !RuntimeShaderMap.Start.read(rec.toFile()).alwaysCloses("2.1.6") || RuntimeShaderMap.Start.read(rec.toFile()).alwaysCloses("2.1.7")) throw new AssertionError("closed " + i);
        }
        now = 1000; starts = 1100; ends = NEVER; started = killed = false;
        new CaptureWaitTest().capture("0100", w, new File("g"), new File("p"), enough, settle, (p, d) -> {}, () -> now > 5_000);
        is(RuntimeShaderMap.Start.read(rec.toFile()).end + " " + RuntimeShaderMap.Start.read(rec.toFile()).closed, "cut 3");
        // 3DECKER-NX: a full disk: the end of the start before this one goes
        RuntimeShaderMap.Start old = new RuntimeShaderMap.Start(); old.end = "limit"; old.write(rec.toFile());
        new File(rec + ".tmp").mkdir(); new File(rec + ".tmp", "x").mkdir();
        ends(w, "cut", null); is(RuntimeShaderMap.Start.read(rec.toFile()).end, ""); new File(rec + ".tmp", "x").delete(); new File(rec + ".tmp").delete();
        first = 20;
        is(run(100, NEVER, 60_000, null), "151 s: true"); is(how, "limit");   // the next start, with the 20 of the one that was cut
        is(run(100, NEVER, NEVER, null), "151 s: true"); is(how, "limit");   // and with none new
    }
}
'''


class ShaderCaptureWait(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
    def test_the_wait_ends_with_the_game(self):
        rs = (BUILD / 'RuntimeShaders.java').read_text(encoding='utf-8')
        sc = (BUILD / 'ShaderCapture.java').read_text(encoding='utf-8')
        words = cut(sc, '    private static final String NOT_READY', '    static File error(File dir)') + '    static File error(File dir) { return new File(dir, "capture-error.txt"); }\n'
        captured = cut(rs, '    static File captureDir(File work)', '    /**\n     * Captures the game')
        front = 'static final long AWAY' + cut(rs, '_MS = 30 * 60_000', '   // 3DECKER-NX: waitFront') + '\n' + cut(rs, '    private boolean waitFront(', '    /** The missing count from the job file')
        captured += cut(rs, '    /** 3DECKER-NX: RuntimeShaderMap.Start\'s file */', '    static File captureDir(File work)')
        capture = cut(rs, '    boolean capture(String titleId', '    /** Points the packer').replace('dev.nxnative.android.BuildConfig', 'BC')
        rm = (BUILD / 'RuntimeShaderMap.java').read_text(encoding='utf-8')
        waits = cut(rm, '    static final long SETTLE_MS', '    // PEANUTS begin: shaders still missing after') \
            + cut(rm, '    static final String CUT = ', '    static final int KEEP = 0')
        with tempfile.TemporaryDirectory(prefix='capture-wait-') as td:
            path = Path(td) / 'CaptureWaitTest.java'
            path.write_text(HARNESS.replace('MAP\n', waits + '\n').replace('FRONT\n', front + '\n').replace('WORDS', words).replace('CAPTURED', captured).replace('CAPTURE\n', capture + '\n'), encoding='utf-8')
            javarun.run(['javac', str(path)], check=True)
            r = javarun.run(['java', f'-Djava.io.tmpdir={td}', '-cp', td, 'CaptureWaitTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_android_is_asked_for_the_end(self):
        rs = (BUILD / 'RuntimeShaders.java').read_text(encoding='utf-8')
        ended = cut(rs, '    private boolean ended(long from)', '    private boolean gameAlive()')
        self.assertIn('am.getHistoricalProcessExitReasons(c.getPackageName(), 0, 16)', ended)
        self.assertIn('if (e.getTimestamp() < from) break;', ended, 'an earlier run of the game is not this start')
        game = (ROOT / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('fail(dev.peanuts.build.ShaderCapture.notReady(miss.toString(), otherDriver, readinessLine));', game)


if __name__ == '__main__':
    unittest.main()
