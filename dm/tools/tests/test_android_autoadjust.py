"""3DECKER-NX: Automatic tuning (AutoAdjust.java, its rule in AdjustPlan.java): the JVM part plays the rule against simulated games (AdjustPlanJvmTest: limited by the GPU, by the
processor, heating, light and heavy scenes in turns, noisy readings, a phone that reports nothing); the wiring part checks that it is off by default, writes no setting of the
player's, touches only its three live changes, and that the engine gives the readings. The engine's own part is in dm/host/tests/t_android_pace.c."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = [REPO / f'android/app/src/jvmtest/java/dev/nxnative/android/{n}JvmTest.java' for n in ('AdjustPlan', 'AdjustRun')]
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(p): return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_simulated_games(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'AdjustPlan.java'), str(JAVA / 'AdjustRun.java'), *map(str, TESTS)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for test in TESTS:
                r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.' + test.stem], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(r.stdout.startswith('ok '), r.stdout)


class Wiring(unittest.TestCase):
    src = read(JAVA / 'AutoAdjust.java')

    def test_off_by_default_and_not_where_there_are_no_readings(self):
        self.assertIn('getInt(KEY, 0)', self.src)
        self.assertIn('static boolean on(Context c) { return works() && mode(c) > 0; }', self.src)
        self.assertIn('!"mali".equals(BuildConfig.NX_FLAVOR)', self.src)
        panel = read(JAVA / 'SidePanel.java')
        self.assertIn('} else note(AutoAdjust.NO_MALI);', panel)
        self.assertIn('It does not work in Switch 2 games yet.', read(REPO / 's2/android/app/src/main/java/dev/nxnative/android/SidePanel.java'))

    def test_writes_nothing_of_the_players(self):
        for m in re.findall(r'\.(?:put\w+|remove)\(([^;]*?)\)\.(?:commit|apply)\(\)', self.src):
            self.assertRegex(m, r'^(KEY\b|Prefs\.gameKey\((FOUND|MARK), )', m)
        for setter in ('ResScale.set(', 'ResScale.push(', 'ResScale.pick(', 'ResScale.global(', 'Prefs.fpsCap(', 'GpuClock.mode(c, v', 'GpuDriver.select(', 'GpuDriver.choice', 'BatterySaver.set', 'frameGenSet', 'Lsfg.'):
            self.assertNotIn(setter, self.src)
        self.assertEqual(re.findall(r'"(DM_\w+)", off', self.src), ['DM_VK_GPU_FLOOR'])   # the one engine switch it sends, besides the scale

    def test_the_players_picks_end_its_part(self):
        self.assertIn('AutoAdjust.userRes();', read(JAVA / 'ResScale.java'))
        self.assertIn('AutoAdjust.userCap();', read(JAVA / 'Prefs.java'))
        self.assertIn('AutoAdjust.newRun(this, id, genv);', read(JAVA / 'GameActivity.java'))
        self.assertIn('pref(c) && !AutoAdjust.on(c)', read(JAVA / 'AutoTune.java'))

    def test_from_the_players_scale_and_not_over_another_helper(self):
        self.assertIn('return ThermalGuard.holds() || HeatMode.holds() || AutoTune.holding();', self.src)
        self.assertIn('AutoAdjust.startScale(c, id, quarters(c, id))', read(JAVA / 'ResScale.java'))   # the one place the run's scale comes from
        self.assertEqual(re.findall(r'\bbase = (.*?);', read(JAVA / 'AdjustRun.java')), ['q'])
        self.assertNotIn('base', re.sub(r'//.*', '', self.src))

    def test_no_slow_motion(self):
        act = read(JAVA / 'GameActivity.java')
        cap = act[act.index('AutoAdjust.Cap30 cap30 = '):]; cap = cap[:cap.index('\n    };')]
        self.assertIn('boolean alone() { return !dev.peanuts.play.PlayMode.online().on() && !dev.peanuts.local.LocalStart.on() && !Fps30.withOthers(); }', cap)
        self.assertIn('boolean can() { return alone() && speedKept() && fps30Host.can(); }', cap)
        self.assertRegex(cap, r'return alone\(\) && Fps30Plan\.sure\(Fps30\.kind\(.*Fps30Plan\.sure\(Fps30Plan\.kind\(.*Prefs\.decouple\(GameActivity\.this, id\)')   # asked at every step while 30 is held
        host = act[act.index('final Fps30.Host fps30Host = '):]; host = host[:host.index('\n    };')]
        for part in ('Prefs.ownFpsCap(', 'Fps30.on(', 'Fps30.refused(', '!Fps30Plan.sure(k)'):
            self.assertIn(part, host)
        self.assertIn('Prefs.ownFpsCap(c, titleId) || Fps30.on(c, titleId)', self.src)   # the player's own 30
        fps = read(JAVA / 'Fps30.java')   # a local room entered while the game runs: with others until the next run, and theirs is set at the run's start only
        self.assertEqual(re.findall(r'(?<![\w.])others = ([^;]+);', fps), ['left = false', 'on', 'true'])
        self.assertIn('if (!others && dev.peanuts.local.LocalStart.active()) {', fps)
        self.assertEqual(len(re.findall(r'theirs\[AdjustPlan\.CAP\] = ', self.src)), 1)
        self.assertNotIn('theirs[k] = false', read(JAVA / 'AdjustRun.java'))
        live = read(JAVA / 'Fps30.java'); live = live[live.index('static void live('):]
        self.assertLess(live.index('AutoAdjust.userCap();'), live.index('h.set(on)'))   # turned on or off while the game runs: theirs

    def test_the_mark(self):
        run = read(JAVA / 'AdjustRun.java')
        change = run[run.index('private boolean change('):]
        self.assertLess(change.index('mark(t, k)'), change.index('side.res('))   # written before the change
        self.assertIn('AutoAdjust.unmark();', re.search(r'public static void stopped\(\) \{.*', read(JAVA / 'ExitWatch.java')).group(0))   # the player's own closing

    def test_no_readings_in_the_log(self):
        for n in re.findall(r'Native\.note\((.*?)\);', self.src):
            self.assertNotRegex(n, r'watts|draws|mhz|gpu50|gpu90|perfStatus|\bst\b')

    def test_engine(self):
        perf = read(REPO / 'dm/gfx/vk_android/vka_perf.c')
        line = re.search(r'return snprintf\(buf, \(size_t\)n, "(age=.*?)",', perf).group(1)
        for k in set(re.findall(r'AutoTune\.num\(st, "(\w+)"\)', self.src)): self.assertIn(k + '=', line)
        self.assertLess(len(line) + 23 * 12, int(re.search(r'char buf\[(\d+)\] = "";\n    if \(nxhost_perf_status\)', read(REPO / 'android/app/src/main/cpp/nxlaunch.c')).group(1)))

    def test_every_language(self):
        said = re.findall(r'"((?:[^"\\]|\\.)+)"', self.src[self.src.index('static final String TITLE'):self.src.index('private static final String[] KNOB')])
        said = [s for s in said if s not in ('Off', 'Balanced')]
        self.assertGreaterEqual(len(said), 23)
        for f in sorted(I18N.glob('*.tsv')):
            have = {l.split('\t')[0] for l in read(f).split('\n') if '\t' in l}
            self.assertEqual([s for s in said if s not in have], [], f.name)


if __name__ == '__main__':
    unittest.main()
