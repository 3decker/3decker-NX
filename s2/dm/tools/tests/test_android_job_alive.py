"""3DECKER-NX: Play on a game whose code is being updated said "Interrupted at … Tap Resume" while the work went on. The launcher read the job's file and wrote its line as
of a job nobody works on, wherever it was not bound to the service. The line is now looked up: running (the process the service wrote beside the job is there), in the
queue, or stopped, and only the last one says Resume. Job.statusText of both apps runs as written over stand-ins, skipped without a JDK; the callers are read from the source."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[4]
S2, S1 = REPO / 's2/android/app/src', REPO / 'android/app/src'
P = 'java/dev/nxnative/android'

ANDROID = {'android/app/ActivityManager.java': '''package android.app;
public class ActivityManager {
    public static class RunningAppProcessInfo { public int pid; public String processName; public RunningAppProcessInfo(int i, String n) { pid = i; processName = n; } }
    public static java.util.List<RunningAppProcessInfo> now = new java.util.ArrayList<>();
    public java.util.List<RunningAppProcessInfo> getRunningAppProcesses() { return now; }
}
''', 'android/content/Context.java': '''package android.content;
public class Context { public <T> T getSystemService(Class<T> c) { try { return c.getDeclaredConstructor().newInstance(); } catch (ReflectiveOperationException e) { throw new Error(e); } } }
'''}

COMMON = r'''package dev.nxnative.android;
import android.app.ActivityManager;
import android.content.Context;
import java.io.File;
import java.nio.file.Files;
class PrepareText {
    static String failedText(String s, String e, boolean f) { return "Failed at " + s; }
    static String READY_CODE_ONLY() { return "Ready"; }
    static String lower(String s) { return s; }
}
class PackPolicy { static final String HOT_AGAIN = "hot again"; }
class Pack { static String incomplete(File p, String t) { return null; } }
class R { static class string { static final int prepare_progress_step = 1, prepare_ready_to_play_2 = 2, prepare_nif_the_phone_is_not = 3, prepare_tap_resume_to_go_on = 4, prepare_waiting_name = 5, prepare_queue = 6; } }
class Tx {
    static final String[] T = {"", "step %d of %d", "Ready", " Go on anyway.", ". Tap Resume to go on.", "Waiting: %s", "Prepare queue"};
    static String s(int id, Object... a) { return String.format(T[id], a); }
}
class PackService { static java.util.List<String> waiting = new java.util.ArrayList<>(); static java.util.List<String> queued(Context c) { return waiting; } }
class JSON { boolean has(String k) { return false; } }
public class JobLine {
    static final String[] STEPS = {"identify", "rewrite"}, STEP_TEXT = STEPS;
    final JSON o = new JSON();
    final File file;
    String state = "running", reason = "";
    JobLine(File f) { file = f; }
    File dir() { return file.getParentFile(); }
    String state() { return state; }
    int current() { return 1; }
    File pack() { return file; }
    String titleId() { return ""; }
    boolean codeOnly() { return false; }
    String error() { return ""; }
    String reason() { return reason; }
    String reasonDetail() { return ""; }
    static String reasonText(String r) { return r; }
    static String capital(String s) { return s; }
    boolean canGoOn() { return true; }
    boolean hotAgain() { return false; }
    String quietText() { return ""; }
    String stepText() { return "Rewriting the game's code"; }
    String stepText(int i) { return STEPS[i]; }
METHODS
    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    static void runs(int pid, String name) { ActivityManager.now.clear(); ActivityManager.now.add(new ActivityManager.RunningAppProcessInfo(1, "a.b")); if (pid > 0) ActivityManager.now.add(new ActivityManager.RunningAppProcessInfo(pid, name)); }
    public static void main(String[] a) throws Exception {
        Context c = new Context();
        JobLine j = new JobLine(new File(a[0], "job.json"));
        MAIN
        System.out.println("ok");
    }
}
'''

BOTH = '''
        check(j.statusText(c).startsWith("Rewriting the game's code") && !j.statusText(c).contains("Resume"), "at work: " + j.statusText(c));
        j.state = "paused"; j.reason = "thermal";
        check(j.statusText(c).startsWith("Paused: thermal") && !j.statusText(c).contains("Resume") && !j.statusText(c).contains("Go on anyway"), "it waits: " + j.statusText(c));
        j.state = "running"; runs(0, null);
        check(j.statusText(c).contains("Tap Resume"), "the packer is gone: " + j.statusText(c));
'''
MAIN2 = '''
        Files.write(new File(a[0], "pack-process").toPath(), "1700000000000 4321".getBytes());
        runs(4321, "a.b:pack");''' + BOTH + '''
        runs(4321, "a.b:pack_s2"); check(!j.statusText(c).contains("Resume"), "inside 3decker-NX the process has another name");
        runs(321, "a.b:pack"); check(j.statusText(c).contains("Tap Resume"), "a later packer works on something else");
        runs(4321, "a.b:gpu_prepare"); check(j.statusText(c).contains("Tap Resume"), "the number went to another process");
        PackService.waiting.add(j.file.getPath());
        check(j.statusText(c).equals("Waiting: Prepare queue · Rewriting the game's code."), "in the queue: " + j.statusText(c));
        j.state = "paused"; j.reason = "user"; check(j.statusText(c).startsWith("Waiting: Prepare queue"), "paused before, now in the queue");
        j.state = "running"; runs(4321, "a.b:pack"); check(j.statusText(c).startsWith("Rewriting"), "it runs already");
        PackService.waiting.clear(); runs(4321, "a.b:pack"); check(new File(a[0], "pack-process").delete() && j.statusText(c).contains("Tap Resume"), "no record");
'''
MAIN1 = '''
        runs(4321, "a.b:pack");''' + BOTH + '''
        runs(4321, "a.b:pack_s2"); check(j.statusText(c).contains("Tap Resume"), "the Switch 2 packer is another one");
'''


def method(text, head):
    i = text.index(head)
    line = text[i:text.index('\n', i) + 1]
    return line if line.rstrip().endswith('}') else text[i:text.index('\n    }\n', i) + 7]


class Callers(unittest.TestCase):
    def test_nobody_says_stopped_without_looking(self):
        for src in (S2, S1):
            for f in sorted(src.glob('*/java/**/*.java')):
                self.assertNotIn('statusText(false)', f.read_text(encoding='utf-8'), f)

    def test_what_blocks_play_did_not_change(self):
        """The line is only told: the job that blocks Play is still found from its file alone"""
        for src in (S2, S1):
            check = (src / 'main' / P / 'PackCheck.java').read_text(encoding='utf-8')
            self.assertIn('if (j != null) return "The pack\'s game code is being rewritten (" + j.name() + ": " + j.statusText(c) + "). Let preparing finish first.";', check)
            self.assertFalse(re.search(r'JobAlive|processAlive|queued\(', check))

    def test_the_service_writes_what_is_read(self):
        s = (S2 / 'ondevice' / P / 'PackService.java').read_text(encoding='utf-8')
        self.assertIn('new File(j.dir(), "pack-process")', s)
        self.assertIn('String record = System.currentTimeMillis() + " " + Process.myPid();', s)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Line(unittest.TestCase):
    def run_line(self, src, main, extra):
        job = (src / 'ondevice' / P / 'Job.java').read_text(encoding='utf-8')
        methods = ''.join('    ' + method(job, h) for h in ('String statusText(Context', 'synchronized String statusText(boolean'))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            files = dict(ANDROID, **{'dev/nxnative/android/JobLine.java': COMMON.replace('METHODS', methods).replace('MAIN', main)}, **extra)
            for name, text in files.items():
                (d / name).parent.mkdir(parents=True, exist_ok=True)
                (d / name).write_text(text, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-d', str(d / 'c')] + [str(d / n) for n in files], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.nxnative.android.JobLine', str(d)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_switch_2(self):
        self.run_line(S2, MAIN2, {'dev/nxnative/android/JobAlive.java': (S2 / 'ondevice' / P / 'JobAlive.java').read_text(encoding='utf-8')})

    def test_switch_1(self):
        alive = method((S1 / 'main/java/dev/peanuts/GameReturn.java').read_text(encoding='utf-8'), 'public static boolean processAlive(')
        self.run_line(S1, MAIN1, {'dev/peanuts/GameReturn.java': 'package dev.peanuts;\nimport android.app.ActivityManager;\nimport android.content.Context;\nimport java.util.List;\n'
                                                                'public class GameReturn {\n    ' + alive + '}\n'})


if __name__ == '__main__':
    unittest.main()
