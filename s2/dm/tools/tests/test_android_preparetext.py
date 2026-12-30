"""Prepare's words for the player on the JVM (android/app/src/main PrepareText.java, Profile.missing): javac compiles them with a stub BuildConfig and
android/app/src/jvmtest's PrepareTextJvmTest. Main texts carry no file path or tool output (those go to the card's Details); a failure offers Retry, Try anyway or
nothing; the progress line never says "0 of 0"; a job of a game the APK does not include gets one sentence and no Retry. Also that the launcher keeps to it: the job
card hides Retry and Play for such a job, and the service refuses to run it. An APK whose translator does not match its own tools gets its own offer (FIX_UPDATE):
the tool's refusal and PrepareText's match are the same text, and the card hides Retry for that install. Skipped without a JDK (the source checks run anyway)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WORDS = REPO / 'android/app/src/main/java/dev/nxnative/android/Words.java'   # the pure classes' text (Words), compiled with them
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
ONDEVICE = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/PrepareTextJvmTest.java'
STUB = '''package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_FPS_PLANS = "";
    public static final String NX_PROFILES = "040074A01BF12000\\tDonkey Kong Bananza\\t22852\\tabcdef012345\\t458752 main=aa";
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Words(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='preparetext_') as t:
            stub = Path(t) / 'BuildConfig.java'
            stub.write_text(STUB)
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', t, str(WORDS), str(SRC / 'PrepareText.java'), str(SRC / 'Profile.java'), str(stub), str(TEST)], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.nxnative.android.PrepareTextJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_progress_jvm(self):
        with tempfile.TemporaryDirectory(prefix='prepareprogress_') as t:
            test = TEST.with_name('PrepareProgressJvmTest.java')
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', t, str(WORDS), str(ONDEVICE / 'PrepareProgress.java'), str(test)], check=True)
            subprocess.run(['java', '-cp', t, 'dev.nxnative.android.PrepareProgressJvmTest'], check=True)


# Job.java's methods run as written, over a minimal stand-in for org.json
JOB = r'''package dev.nxnative.android;
import java.io.File;
import java.util.HashMap;
class JSONException extends Exception { private static final long serialVersionUID = 1; }
class JSONObject {
    final HashMap<String, Object> m = new HashMap<>();
    JSONObject put(String k, Object v) throws JSONException { m.put(k, v); return this; }
    void remove(String k) { m.remove(k); }
    JSONObject getJSONObject(String k) throws JSONException { return (JSONObject) m.get(k); }
    String optString(String k) { return optString(k, ""); }
    String optString(String k, String d) { Object v = m.get(k); return v == null ? d : v.toString(); }
    boolean optBoolean(String k, boolean d) { Object v = m.get(k); return v == null ? d : (Boolean) v; }
}
public class JobAnywayFixture {
    static final String[] STEPS = {"identify", "rewrite", "split", "shaders", "pack"};
    static final int SHADERS = 3, FIRST_CHAIN_STEP = SHADERS;
    static class Outputs { static boolean complete(File f) { return true; } }
    final JSONObject o = new JSONObject();
    JobAnywayFixture() throws JSONException { o.put("steps", new JSONObject()); }   // a job.json from before the field
    static JSONObject apk() { return new JSONObject(); }
    boolean codeOnly() { return o.optBoolean("code_only", false); }
    String buildKey() { return "k"; }
    File dir() { return new File("."); }
    String state() { return o.optString("state"); }
    METHODS
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    void stop(String red) { fail(PrepareText.toolStopped("Step", 1, red, null, true)); }
    public static void main(String[] a) throws Exception {
        String file = "[RED] cannot publish a complete shader survey: 1 unreadable file(s), first: a.pak: bad", many = "[RED] 3384 of 8157 shaders did not build: no library written (DMSH_VK_REQUIRE_ALL)";
        JobAnywayFixture j = new JobAnywayFixture();
        check(!j.shadersAnyway() && !j.tryAnyway() && !j.offersAnyway(), "a job without the field: off, nothing offered");
        j.stop(file); check(j.offersAnyway(), "the file's card offers it"); j.acceptAnyway();
        check(j.tryAnyway() && !j.shadersAnyway() && !PrepareText.canLeaveOut(many, j.shadersAnyway()), "an unreadable file accepts no missing shaders");
        j.stop(file); check(!j.offersAnyway(), "accepted already: not offered twice");
        j.stop(many); check(j.offersAnyway(), "the shaders' card still offers its own, after the file's"); j.acceptAnyway();
        check(j.shadersAnyway() && PrepareText.canLeaveOut(many, j.shadersAnyway()), "accepted: goes on");
        j.stop(many); check(!j.offersAnyway(), "not offered twice");
        j.resetChainSteps();
        check(!j.shadersAnyway() && j.tryAnyway() && !PrepareText.canLeaveOut(many, j.shadersAnyway()), "another app version starts the shader steps over: asked again");
        j.stop(many); check(j.offersAnyway(), "and the card offers it again");
        JobAnywayFixture s = new JobAnywayFixture(); s.stop(many); s.acceptAnyway();
        check(s.shadersAnyway() && !s.tryAnyway(), "missing shaders accept no unreadable file");
        s.o.put("code_only", true); s.resetChainSteps(); check(!s.shadersAnyway(), "also in a job of the code only");
        s.stop("[RED] none of 9 shaders did build: no shader library was kept"); check(!s.offersAnyway(), "nothing built: no offer");
        System.out.println("ok");
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class JobAnyway(unittest.TestCase):
    def test_each_card_accepts_only_what_it_names(self):
        job = (ONDEVICE / 'Job.java').read_text(encoding='utf-8')
        def method(head):
            i = job.index(head); line = job[i:job.index('\n', i) + 1]
            return line if line.rstrip().endswith('}') else job[i:job.index('\n    }\n', i) + 7]
        methods = '\n'.join('    ' + method(h) for h in ('synchronized void resetChainSteps()', 'synchronized void state(String state', 'synchronized void fail(', 'synchronized String fix()',
            'synchronized boolean tryAnyway()', 'synchronized void tryAnyway(', 'synchronized boolean shadersAnyway()', 'synchronized boolean offersAnyway()', 'synchronized void acceptAnyway()'))
        with tempfile.TemporaryDirectory(prefix='jobanyway_') as t:
            stub, src = Path(t) / 'BuildConfig.java', Path(t) / 'JobAnywayFixture.java'
            stub.write_text(STUB); src.write_text(JOB.replace('METHODS', methods), encoding='utf-8')
            subprocess.run(['javac', '-encoding', 'UTF-8', '-d', t, str(WORDS), str(SRC / 'PrepareText.java'), str(SRC / 'Profile.java'), str(stub), str(src)], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.nxnative.android.JobAnywayFixture'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)
        self.assertIn('j.acceptAnyway();', (ONDEVICE / 'Ondevice.java').read_text(encoding='utf-8'))


class Wiring(unittest.TestCase):
    def test_service_refuses_a_game_not_included(self):   # the trigger: a remembered job of a game this APK has no profile for ran its steps on Retry
        src = (ONDEVICE / 'PackService.java').read_text(encoding='utf-8')
        work = src[src.index('private void work()'):]
        self.assertLess(work.index('Profile.missing(j.titleId(), j.name())'), work.index('dropOtherSplitScans(j)'), 'checked before any step runs')
        self.assertIn('j.fail(PrepareText.notIncluded(missing))', work)
        self.assertNotIn('j.state("failed"', src, 'every failure goes through Job.fail (short text, Details, the offer)')

    def test_card_offers_only_what_can_work(self):
        src = (ONDEVICE / 'Ondevice.java').read_text(encoding='utf-8')
        self.assertIn('go.setVisibility(noFix || broken ? View.GONE : View.VISIBLE)', src, 'no Retry that cannot succeed')
        self.assertIn('play.setVisibility(noFix ? View.GONE : View.VISIBLE)', src)
        self.assertIn('anyway.setVisibility(!alive && !noFix && job.offersAnyway() ? View.VISIBLE : View.GONE)', src, 'Try anyway only where the job can go on with a check relaxed')
        self.assertNotIn('" · update " + job.version()', src, 'no raw version number in the card\'s title line')

    def test_translator_mismatch_is_the_tools_text(self):   # the trigger (2026-11-10): an APK with a stale translator library; its card said Tap Retry
        java = (SRC / 'PrepareText.java').read_text(encoding='utf-8')
        m = re.search(r'static final String XLATE_MISMATCH = "([^"]+)";', java)
        self.assertIsNotNone(m, 'PrepareText.XLATE_MISMATCH')
        tool = (REPO / 'dm/gfx/tools/vk_android_build.py').read_text(encoding='utf-8')
        self.assertIn(f"sys.exit('\\n'.join('[RED] {m.group(1)}' + b for b in _bad))", tool, 'check_translator refuses with the text PrepareText matches')
        self.assertIn('if (red.startsWith(XLATE_MISMATCH))', java)

    def test_broken_app_card(self):   # FIX_UPDATE: no Retry while the install it failed under is there; Check for updates where the app has an updater
        card = (ONDEVICE / 'Ondevice.java').read_text(encoding='utf-8')
        self.assertIn('boolean broken = failed && !alive && job.brokenApk(Job.installed(a));', card)
        self.assertIn('update.setVisibility(broken && Updater.available(a) ? View.VISIBLE : View.GONE);', card)
        self.assertIn('Updater.checkNow(a)', card)
        svc = (ONDEVICE / 'PackService.java').read_text(encoding='utf-8')
        self.assertIn('if (PrepareText.FIX_UPDATE.equals(j.fix())) j.failApk(Job.installed(this));', svc)
        job = (ONDEVICE / 'Job.java').read_text(encoding='utf-8')
        self.assertIn('o.remove("fail_apk");', job, 'a new state forgets the install it failed under')
        self.assertIn('o.optLong("fail_apk", -1) == installed', job)

    def test_try_anyway_relaxes_only_named_checks(self):
        src = (ONDEVICE / 'PackService.java').read_text(encoding='utf-8')
        self.assertIn('DumpCheck.check(j.dump(), false, j.tryAnyway(), j.program(), j.version())', src)   # (and the job's program: a Switch 2 Edition's program 1 on the generic host)
        # 3DECKER-NX: Job.relaxed() is Try anyway, or a game.tsv also_build row's build (Mario Kart World 1.9.0), whose split is not the build row's tables
        self.assertIn('j.relaxed() ? null : splitMatchesProfile(j, split)', src)
        self.assertIn('PackEngine.setenv("DMSH_VK_REQUIRE_ALL", !generated && j.relaxed() ? "0" : "1")', src)
        job = (ONDEVICE / 'Job.java').read_text(encoding='utf-8')
        self.assertIn('boolean relaxed() { return tryAnyway() || o.optBoolean("relaxed_checks", false); }', job)
        self.assertIn('PrepareText.toolStopped(Job.stepText(i), code, why, log.getPath(), generated)', src)
        # what is left out without asking: only for a game with no bundled profile that the layer can build shaders for in play, after a second try (canLeaveOut)
        self.assertIn('if (generated && !engine.simulated() && (s.equals("shaders") || ShaderLibs.layerCovers(j.titleId(), Prefs.layerEnv(this, j.titleId()))) && PrepareText.canLeaveOut(why, j.shadersAnyway()) && leavesOut.add(s))', src)
        self.assertIn('PackEngine.setenv("DM_SHADERS_ANYWAY", j.shadersAnyway() ? "1" : "0")', src)   # over the limit, the player's choice (prepare_partial.py)
        self.assertIn('leavesOut.contains(s) ? "dm/gfx/tools/prepare_partial.py" : "dm/gfx/tools/prepare_shaders.py"', src)
        self.assertLess(src.index('leavesOut.clear();'), src.index('while ((i = j.next()) >= 0)'), 'each run of the job tries everything again first')
        self.assertGreater(src.index('PackEngine.setenv("DMSH_VK_REQUIRE_ALL"'), src.index('else PackEngine.setenv(key, value);'))

    def test_generated_split_restarts_after_chain_change(self):
        job = (ONDEVICE / 'Job.java').read_text(encoding='utf-8')
        reset = job.split('void resetChainSteps()', 1)[1].split('\n    }', 1)[0]
        self.assertIn('buildKey() == null && Outputs.complete(new File(dir(), "split"))', reset)
        self.assertIn('? FIRST_CHAIN_STEP : FIRST_CHAIN_STEP - 1', reset)


if __name__ == '__main__':
    unittest.main()
