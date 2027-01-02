"""3DECKER-NX: why the app itself stopped, outside a game, in a report (AppStop, agreed by the project's owner on 2027-01-01): the kind of reason Android gives and, when the app did not respond, the
main thread's frames of this app's own code. With made-up private data in every part of Android's record: none of it may leave the phone."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
T = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'
A, P = 'dev.nxnative.android.', 'dev.peanuts.'
HAS = [A + 'MainActivity', A + 'MainActivity$1', P + 'ui.Sheet', A + 's2.Pack', A + 'Other']
# a trace as Android writes one for an app that did not respond, with something of a player in each place that is not the app's code
TRACE = '''Subject: Input dispatching timed out (AnaSecreta /storage/emulated/0/Mis Juegos/FIFA 23.nsp is not responding)

----- pid 4242 at 2027-01-01 10:00:00.000000000-0500 -----
Cmd line: com.otra.app
Build fingerprint: 'marca/AnaSecreta/modelo:14/X/1:user/release-keys'
ABI: 'arm64'
suspend all histogram:\tSum: 1us
DALVIK THREADS (52):
"main" prio=5 tid=1 Blocked
  | group="main" sCount=1 ucsCount=0 flags=1 obj=0x72a1b2c3 self=0xb400007a1b2c3d4e
  | held mutexes=
  native: #00 pc 000000000004f0a8  /data/app/~~Zz==/com.otra.app-Yy==/lib/arm64/libsecreta.so (ana+28)
  at java.io.File.list(File.java:1133)
  at com.otra.app.Espia.mirar(Espia.java:10)
  at dev.nxnative.android.MainActivity$1.run(MainActivity.java:321)
  - waiting to lock <0x0a1b2c3d> (a java.lang.String "ana@correo.es") held by thread 17
  - locked <0x0e1b2c3d> (a dev.nxnative.android.Other)
  at dev.peanuts.ui.Sheet.show(Sheet.java:88)
  at dev.nxnative.android.s2.Pack.<init>(Pack.java:7)
  at dev.nxnative.android.Inventada.ana(Inventada.java:5)
  at dev.nxnative.android.MainActivity.onCreate(AnaSecreta 203.0.113.77.java:9)
  at dev.nxnative.android.MainActivity.lambda$open$3(MainActivity.java:45)
  at android.os.Handler.dispatchMessage(Handler.java:106)
  at com.android.internal.os.ZygoteInit.main(ZygoteInit.java:971)

"AnaSecreta" prio=5 tid=17 Runnable
  at dev.nxnative.android.Other.hilo(Other.java:3)

----- end 4242 -----
'''
PRIVATE = ('Ana', 'ana@', 'correo', '203.0', '/storage', 'Mis Juegos', 'FIFA', '.nsp', 'com.otra', 'Espia', 'libsecreta', '0x', 'hilo', 'Inventada', '.java', '4242', 'release-keys', 'Handler', 'File')
LINE = 'not responding | ' + ' < '.join((A + 'MainActivity$1.run:321', P + 'ui.Sheet.show:88', A + 's2.Pack.<init>:7', A + 'MainActivity.lambda$open$3:45'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Line(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='appstop_'))
        javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(cls.tmp)] + [str(J / f'{n}.java') for n in ('AppStop', 'ExitNotice', 'Feedback', 'GpuStop', 'SendOnce', 'NewLines')]
                    + [str(T / 'AppStopJvmTest.java')], check=True)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *a):
        r = javarun.run(['java', '-cp', str(self.tmp), 'dev.nxnative.android.AppStopJvmTest', *map(str, a)], stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 0)
        return r.stdout if isinstance(r.stdout, str) else r.stdout.decode('utf-8')

    def line(self, trace, has=HAS):
        f = self.tmp / 'trace.txt'
        if trace is None: f.unlink(missing_ok=True)
        else: f.write_bytes(trace.encode('utf-8'))
        whole, without = self.java('line', f, ','.join(has)).split('\n--\n')
        self.assertEqual(without, 'format: 1\ncategory: crash')   # the log left out: the line does not go
        self.assertEqual(whole.split('\n')[:2], ['format: 1', 'category: crash'])
        l = [x for x in whole.split('\n')[2:] if x]
        self.assertLessEqual(len(l), 1)
        return l[0].removeprefix('app_stopped: ') if l else None

    def test_only_the_apps_own_code(self):
        said = self.line(TRACE)
        self.assertEqual(said, LINE)
        for p in PRIVATE: self.assertNotIn(p, said)

    def test_private_data_in_a_frame_of_ours(self):
        """a frame that has anything more than a class the app has, a method and a line is left out whole"""
        good = 'at dev.peanuts.ui.Sheet.show(Sheet.java:88)'
        self.assertIn(good, TRACE)
        for bad in ('at dev.peanuts.ui.Sheet.show(Sheet.java:88) AnaSecreta', 'at dev.peanuts.ui.Sheet.show(/storage/emulated/0/Ana.java:88)', 'at dev.peanuts.ui.Sheet.ana@correo.es(Sheet.java:88)', 'at dev.peanuts.ui.Sheet.show(Ana.kt:88)',
                    'at dev.peanuts.ui.Ana.show(Ana.java:88)', 'at dev.peanuts.ui.Sheet.show(Sheet.java:1094861636)', 'at dev.peanuts.ui.Sheet.niña(Sheet.java:88)', 'AnaSecreta at dev.peanuts.ui.Sheet.show(Sheet.java:88)'):
            self.assertEqual(self.line(TRACE.replace(good, bad)), LINE.replace(P + 'ui.Sheet.show:88 < ', ''), bad)

    def test_without_a_stack_or_without_our_code(self):
        self.assertEqual(self.line(None), 'not responding | no stack kept')
        self.assertEqual(self.line('AnaSecreta\n'), 'not responding | no stack kept')
        self.assertEqual(self.line(TRACE, ['none']), "not responding | not in the app's code")   # and not the other thread's

    def test_at_most_twelve(self):
        many = '"main" prio=5 tid=1 Native\n' + ''.join(f'  at dev.peanuts.ui.Sheet.m{i}(Sheet.java:{i})\n' for i in range(1, 60))
        said = self.line(many)
        self.assertEqual(said.count(' < '), 11); self.assertIn('Sheet.m1:1 ', said); self.assertTrue(said.endswith('.m12:12'))

    def test_a_line_made_elsewhere_is_looked_at_again(self):
        for v in (LINE, 'out of memory', 'not responding | no stack kept'): self.assertIn('app_stopped: ' + v, self.java('put', v))
        for v in ('AnaSecreta', 'out of memory | AnaSecreta', 'not responding', 'not responding | AnaSecreta', LINE + ' AnaSecreta', LINE + ' < com.otra.app.Espia.mirar:1', 'not responding: AnaSecreta', 'out of memory AnaSecreta'):
            self.assertNotIn('app_stopped', self.java('put', v), v)

    def test_the_kinds(self):
        desc = 'AnaSecreta com.otra.app /storage/emulated/0/x.nsp'
        want = {2: 'ended by a signal', 3: 'out of memory', 4: 'error in the app', 5: 'crash in native code', 6: 'not responding', 7: 'could not start', 9: 'too many resources', 17: "over Android's memory limit for one app"}
        for r in range(0, 19): self.assertEqual(self.java('kind', r, 0, desc), want.get(r, 'null'), r)
        for r in range(0, 19): self.assertEqual(self.java('kind', r, 1, desc), want[r] if r in (4, 5, 6) else 'null', r)   # in the background Android takes apps away: no fault
        self.assertEqual(self.java('kind', 13, 0, 'MemoryLimiter:AnonSwap AnaSecreta'), want[17])   # Android's words are read, never said
        self.assertEqual(self.java('kind', 3, 0, 'SwipeUpClean'), 'null')   # the player closed it

    def test_only_of_the_last_days_and_this_version(self):
        day, now = 86400_000, 10**12
        for at, upd, yes in ((now - day, 0, 'true'), (now - 8 * day, 0, 'false'), (now - day, now - 3600_000, 'false'), (now + 1, 0, 'false')): self.assertEqual(self.java('recent', at, now, upd), yes)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CrashAndroid(Line):
    """crash_android, of a game's crash: the numbers, and words of ours for what Android's description is known to say"""
    for _n in [n for n in dir(Line) if n.startswith('test_')]: locals()[_n] = None   # only its own

    def said(self, v):
        r = re.search(r'^crash_android: (.*)$', self.java('android', v).split('\n--\n')[0], re.M)
        return r and r[1]

    def test_the_description_is_never_said(self):
        own = 'AnaSecreta com.otra.app /storage/emulated/0/Mis Juegos/x.nsp ana@correo.es deviceId=5 x=120'
        for d, want in (('', ''), (own, ''), ('crash', ''), ('crash|J:0', ''), ('[lmkd subreason] ' + own, ', low memory killer'), ('[OOM KILL] oom ' + own, ', out of memory kill'), ('oom_kill', ', out of memory kill'), ('zoom room', ''),
                        ('umms1_normal_mem_pressure', ', memory pressure'), ('umms_pressure', ', memory pressure'), ('MemoryLimiter:AnonSwap', ', memory limiter'), ('[Swipe-up clean] manual_swipUpClean', ', swiped away'),
                        ('SwipeUpClean', ', swiped away'), ('OneKeyClean', ', cleaned by the phone'), ('[UNKNOWN] o-kill(40)', ', o-kill'), ('[TOO MANY EMPTY PROCS] too many empty', ', too many empty processes'),
                        (f'user request after error: Input dispatching timed out (e875c2b {own} is not responding. Waited 5001ms for MotionEvent(action=DOWN, x=120)).', ', input timed out at a touch'),
                        (f'Input dispatching timed out ({own} is not responding. Waited 5001ms for FocusEvent(hasFocus=false)).', ', input timed out at a focus change'),
                        ('Input dispatching timed out (Application does not have a focused window)', ', input timed out, no focused window'),
                        (f'Input dispatching timed out ({own}). Buffer processing is stuck due to an unsignaled fence', ', input timed out, the picture waits for the GPU'), ('Input dispatching timed out ' + own, ', input timed out')):
            for bg in '', ', in the background':
                line = f'reason 13, status 0{bg}'
                self.assertEqual(self.said(line + (', ' + d if d else '')), line + want, d)
                self.assertEqual(self.said(line + want), line + want)   # its own words again: the same

    def test_only_the_form_of_the_line(self):
        self.assertEqual(self.said('reason -1, status 139'), 'reason -1, status 139')
        for bad in ('AnaSecreta', 'reason 5', 'reason Ana, status 0', 'AnaSecreta reason 5, status 11', 'reason 5, status 11 AnaSecreta'): self.assertIsNone(self.said(bad), bad)

    def test_the_crash_groups_read_it(self):
        """tools/reports/group_crashes.py looks at the two numbers"""
        s = (REPO / 'tools/reports/group_crashes.py').read_text(encoding='utf-8')
        self.assertIn('code = r.split(",")[0].replace("reason ", "")', s); self.assertIn(r'st = re.search(r"status (\d+)", r)', s)


class Told(unittest.TestCase):
    def test_where_it_is_asked(self):
        w = (J / 'ExitWatch.java').read_text(encoding='utf-8')
        part = w[w.index('static String appStop('):w.index('private static boolean isOurs')]
        self.assertIn('!c.getPackageName().equals(e.getProcessName())', part)   # the app's own process, not a game's
        self.assertEqual(part.count('getDescription'), 1); self.assertIn('AppStop.kind(e.getReason(), e.getDescription(), ', part)

    def test_the_player_sees_it_and_can_leave_it_out(self):
        flow = (J / 'FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('String stop = log != null && (k == Feedback.Kind.CRASH || k == Feedback.Kind.BUILD) ? ExitWatch.appStop(a) : null;', flow)
        self.assertIn('if (stop != null) f.put(Feedback.APP_STOPPED, stop);', flow)
        self.assertIn('f.containsKey(Feedback.APP_STOPPED) ? t(a, APP_STOP_NOTE)', flow)
        self.assertIn('noLog[0] ? Feedback.withoutLog(base) : base', flow)
        note = re.search(r'APP_STOP_NOTE = "(.*)";', flow)[1]
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            rows = dict(l.split('\t', 1) for l in (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l)
            self.assertIn('app_stopped', rows.get(note, ''), lang)

    def test_not_in_a_question(self):
        for n in ('AskDev', 'AskDevForm'): self.assertNotRegex((J / f'{n}.java').read_text(encoding='utf-8'), r'appStop|APP_STOPPED')

    def test_the_privacy_page(self):
        es, en = (REPO / 'PRIVACY.md').read_text(encoding='utf-8').split('\n## English\n')
        for t in ('app_stopped', '12 como máximo', 'si desmarcas la casilla, no se manda', 'últimos 7 días'): self.assertIn(t, es)
        for t in ('app_stopped', '12 at most', 'if you untick the box, it is not sent', 'last 7 days'): self.assertIn(t, en)


if __name__ == '__main__': unittest.main()
