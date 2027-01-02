"""3DECKER-NX: "When the phone gets hot" (HeatPlan.java, HeatMode.java in both launchers): the JVM part runs HeatPlanJvmTest (skipped without a JDK); the rest checks that
the two launchers carry the same rule, words and key, that it changes nothing by default, writes none of the player's settings, looks at the memory and the game's speed first,
and that the Heat guard and AutoTune stay out of its way."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # run as a script with python -I
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
S1 = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/HeatPlanJvmTest.java'


def read(p): return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(S1 / 'HeatPlan.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.HeatPlanJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)

    def test_the_games_with_a_720p_row(self):
        """Profile.larger on rows as the build writes them (scale:<size>=<scale>/<mode>,...)"""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            body = read(S2 / 'Profile.java')
            cut = lambda start: body[body.index(start):body.index('\n    }\n', body.index(start)) + 7]
            (t / 'P.java').write_text('final class P { String resolution;\n' + ''.join(cut(s) for s in (
                '    boolean larger(', '    String windowRow(', '    private String scalePick(', '    private static int[] size(')) + '''
    public static void main(String[] a) {
        P p = new P();
        p.resolution = "scale:original=1/console,2560x1440=1/console,1920x1080=0/handheld,1280x720=2/handheld,960x540=2/handheld";
        String r = "";
        for (String s : new String[] {"original", "2560x1440", "1920x1080", "1280x720", "960x540"}) r += p.larger(s, "1280x720") ? "1" : "0";
        p.resolution = "scale:2560x1440=1/console,1920x1080=0/handheld";
        r += p.larger("2560x1440", "1280x720") ? "1" : "0";
        p.resolution = "";
        r += p.larger("2560x1440", "1280x720") && !p.resolution.isEmpty() ? "1" : "0";
        System.out.print(r);
    }
}
''', encoding='utf-8')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t), str(t / 'P.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', str(t), 'P'], capture_output=True, text=True)
            self.assertEqual(r.stdout, '1110000')


class Wiring(unittest.TestCase):
    def test_one_rule_and_the_same_words(self):
        self.assertEqual(read(S1 / 'HeatPlan.java'), read(S2 / 'HeatPlan.java'))
        a, b = read(S1 / 'HeatMode.java'), read(S2 / 'HeatMode.java')
        for name in ('KEY', 'NOTE', 'NO_SMOOTH', 'NO_SHARP', 'SAID_SMOOTH', 'SAID_SHARP', 'NAMES'):
            m = [re.search(r'\b' + name + r' = (.*?);', s).group(1) for s in (a, b)]
            self.assertEqual(m[0], m[1], name)

    def test_nothing_by_default(self):
        self.assertIn('getInt(KEY, HeatPlan.NONE)', read(S1 / 'HeatMode.java'))
        self.assertIn('if (f == null) return HeatPlan.NONE;', read(S2 / 'HeatMode.java'))
        self.assertIn('getField("heatMode").set(null, heat);', read(S1 / 'S2.java'))
        self.assertIn('public static volatile Function<Context, Integer> heatMode;', read(S2 / 'S2Hooks.java'))
        for d in (S1, S2):
            self.assertIn('if (m == HeatPlan.NONE && plan.held() == HeatPlan.NONE) return;', read(d / 'HeatMode.java'))

    def test_the_players_settings_stay(self):
        for d in (S1, S2):
            s = read(d / 'HeatMode.java')
            self.assertEqual(s.count('.edit()'), 1)   # set(): its own key
            for w in ('Prefs.fpsCap(c, id, ', 'Prefs.gameWindow(c, id, ', 'Prefs.opMode(c, id, ', 'Prefs.resPreset(', 'ResScale.set(', 'ResScale.push('):
                self.assertNotIn(w, s)

    def test_the_players_own_pick_wins(self):
        self.assertIn('HeatMode.userRes();', read(S1 / 'ResScale.java').split('static void push(')[1][:300])
        self.assertIn('HeatMode.userRes();', read(S2 / 'SidePanel.java').split('private void applyResolution(')[1][:400])
        for d in (S1, S2):
            self.assertIn('HeatMode.userCap();', read(d / 'Prefs.java').split('static void fpsCap(Context c, String titleId, Integer v) {')[1][:120])

    def test_memory_and_speed_first(self):
        a, b = read(S1 / 'HeatMode.java'), read(S2 / 'HeatMode.java')
        self.assertIn('if (!down) return room(c) && ResScale.sendLive(c, from);', a)
        self.assertIn('!= null && room(c);', b)
        self.assertIn('if (to == null || !down && !room(c)) return false;', b)
        self.assertIn('NEED = 1280L << 20;', b)
        for s in (a, b): self.assertIn('if (plan.held() == HeatPlan.SHARP && !speedFree(c, id)) m = HeatPlan.NONE;', s)
        self.assertIn('p.decoupled && Prefs.decouple(c, id)', a)
        self.assertIn('Prefs.paced(id) && Prefs.decouple(c, id)', b)

    def test_the_others_wait(self):
        self.assertIn('if (!on(c) || HeatMode.on(c)) {', read(S1 / 'ThermalGuard.java'))
        t = read(S1 / 'AutoTune.java')
        self.assertIn('support > 0 && on(c) && !HeatMode.on(c)', t)
        self.assertIn('if (!on(c) || HeatMode.on(c)) {', t)
        self.assertIn('if (ThermalGuard.holds()) return;', read(S1 / 'HeatMode.java'))

    def test_started_and_shown(self):
        g = read(S1 / 'GameActivity.java')
        self.assertIn('HeatMode.start(this, ui, heatHost,', g); self.assertIn('HeatMode.newRun(id);', g)
        g = read(S2 / 'GameActivity.java')
        self.assertEqual(g.count('heatStart();'), 2); self.assertIn('HeatMode.env(env);', g)
        for d, row in ((S1, 'HeatMode.row(a, g, again)'), (S2, 'HeatMode.row(a, id, again)')):
            self.assertIn(row, read(d / 'GameSettings.java')); self.assertIn('head(', read(d / 'SidePanel.java')); self.assertIn('HeatMode.', read(d / 'SidePanel.java'))
        self.assertIn('HeatMode.defaultRow(this)', read(S1 / 'MainActivity.java'))

    def test_seven_languages(self):
        s = read(S1 / 'HeatMode.java')
        texts = re.findall(r'"([^"]+)"', re.search(r'NAMES = \{(.*?)\}', s).group(1)) + [re.search(r'\b' + n + r' = "(.*?)";', s).group(1) for n in
                 ('TITLE', 'NOTE', 'NO_SMOOTH', 'NO_SHARP', 'SAID_SMOOTH', 'SAID_SHARP')] + ['For this game']
        for l in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            have = {x.split('\t')[0] for x in read(REPO / f'android/app/src/main/assets/3decker-nx/i18n/{l}.tsv').split('\n')}
            for t in texts: self.assertIn(t, have, l)


SHARED = ('HeatState.java', 'HeatRead.java', 'SurfaceTemp.java')
PANELS = {'S1': ('Overlay.java', '../../peanuts/overlay/Hud.java', '../../peanuts/ui/StatsView.java'), 'S2': ('Overlay.java', 'LowerStats.java')}


class HeatPanel(unittest.TestCase):
    """What the stats panels say about heat: HeatState (the words), HeatRead (one reading for all), SurfaceTemp (the phone's own sensor)"""
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_state_and_surface(self):
        with tempfile.TemporaryDirectory() as t:
            stub = Path(t) / 'src/android/os/SystemClock.java'
            stub.parent.mkdir(parents=True)
            stub.write_text('package android.os;\npublic final class SystemClock { public static long elapsedRealtime() { return 0; } }\n', encoding='utf-8')
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(stub)] + [str(S1 / n) for n in ('HeatPlan.java', 'HeatState.java', 'SurfaceTemp.java')]
                            + [str(TEST.with_name('HeatStateJvmTest.java'))], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.HeatStateJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)

    def test_one_source(self):
        for n in SHARED: self.assertEqual(read(S1 / n), read(S2 / n), n)
        for d in (S1, S2):
            self.assertIn('HeatRead.read(c, false);', read(d / 'HeatMode.java'))
            for n in PANELS['S1' if d is S1 else 'S2']:
                s = read(d / n)
                for w in ('HeatRead.state()', 'HeatRead.detail()', 'HeatRead.surface()', 'HeatState.phrase(' if 'Hud' not in n else 'HeatState.word('): self.assertIn(w, s, n)
                for w in ('SurfaceTemp.celsius()', 'getThermalHeadroom(10);', 'getCurrentThermalStatus();', 'Compat.headroom('): self.assertNotIn(w, s, n)

    def test_no_decision_uses_the_surface(self):
        for d in (S1, S2):
            for n in ('HeatMode.java', 'HeatPlan.java', 'HeatState.java'):
                for w in ('SurfaceTemp', 'surface()'): self.assertNotIn(w, read(d / n), n)
        s = read(S1 / 'SurfaceTemp.java')
        for w in ('"xo-therm"', '"quiet-therm"', '"sys-therm'): self.assertNotIn(w, s)   # board sensors, not the surface

    def test_headroom_is_not_asked_too_often(self):
        s = read(S1 / 'HeatRead.java')
        self.assertIn('HEADROOM_MS = 9_000, APART_MS = 1_000', s)
        self.assertEqual(s.count('pm.getThermalHeadroom('), 1)

    def test_words_in_seven_languages(self):
        s = read(S1 / 'HeatState.java').split('// ---- The words')[1]
        words = [w for w in re.findall(r'"([^"]*)"', s) if w] + ['Surface', 'Heat', 'Battery', 'Chip', 'Chip \u25b2{}\u00b0', 'Phone temperature (its case, else the battery)']
        self.assertEqual(len(words), 15)
        for l in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            have = dict(x.split('\t', 1) for x in read(REPO / f'android/app/src/main/assets/3decker-nx/i18n/{l}.tsv').split('\n') if '\t' in x)
            for w in words:
                self.assertIn(w, have, l)
                self.assertEqual(w.count('{}'), have[w].count('{}'), (l, w))


if __name__ == '__main__':
    unittest.main()
