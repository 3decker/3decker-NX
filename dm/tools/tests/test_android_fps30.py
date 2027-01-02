"""3DECKER-NX: Run at 30 fps and "30 fps in your games" (Fps30Plan.java, Fps30.java, Profile.speed30, peanuts/speed-at-30.tsv). The JVM part runs Fps30PlanJvmTest and puts every
profile of the repository through the rule (python test_android_fps30.py groups prints the sizes); the rest checks the wiring, that it is off by default and the words' tables."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun  # UTF-8 javac/java and a timeout on every OS
import test_android_frame_rate_games as frame

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/Fps30PlanJvmTest.java'
RULE = [JAVA / n for n in ('Profile.java', 'FrameRateCaps.java', 'FrameCap.java', 'Fps30Plan.java', 'ExitNotice.java')]
GROUPS = r'''package dev.nxnative.android;
import java.nio.file.*;
public final class Groups {
    public static void main(String[] a) throws Exception {
        for (Profile p : Profile.parse(new String(Files.readAllBytes(Paths.get(a[0])), "UTF-8"))) {
            boolean lim = FrameRateCaps.limited(p);
            // a game with engine rows: as after its first run, where its host answers with 30 (an fps_lock row, the profile's fps_target held by the engine, a frame step); else the list has no 30
            int rates = FrameRateCaps.startRates(p, null);
            if (!lim && rates < 0 && (!p.fpsLocks.isEmpty() || p.steps)) rates = FrameRateCaps.VSYNC_RATES;
            boolean has30 = FrameRateCaps.contains(lim ? FrameRateCaps.paceCaps(p) : FrameRateCaps.targetCaps(p, rates), 30);
            // the cap group, in a run that started at 30: fps30Host goes back to the saved cap's rate. The same the start would have given: a line of its own (decoupled, or ownedBefore:
            // present pacing among them), else the profile's limit, which the host takes by itself
            if (lim && has30 && !p.decoupled && !FrameRateCaps.ownedBefore(p) && p.fpsPlan120.isEmpty()) {
                int v = FrameRateCaps.normalize(p.fpsLimit, FrameRateCaps.paceMax(p));
                if (!p.fpsModes.isEmpty()) v = p.fpsMode(v);
                v = Math.max(v, v > 0 ? p.fpsLimitMin : 0);
                if (FrameRateCaps.limitRate(v, 120) != p.fpsLimit) throw new AssertionError(p.titleId + ": goes back to " + FrameRateCaps.limitRate(v, 120) + ", starts at " + p.fpsLimit);
            }
            if (lim && p.optInPresentRate() && FrameRateCaps.defaultLimit(p) == FrameRateCaps.GAME_OWNED) throw new AssertionError(p.titleId + ": present pacing with no limit at the start");
            System.out.println(p.titleId + "|" + Fps30Plan.kind(p, has30, true) + "|" + (!lim && p.fpsTarget > 0 && !has30 ? "target" : ""));
        }
    }
}
'''


def read(p): return Path(p).read_text(encoding='utf-8')


def groups():
    titles = sorted(p.parent.name for p in frame.GAMES.glob('*/game.tsv') if re.fullmatch(r'0[0-9A-F]{15}', p.parent.name))
    with tempfile.TemporaryDirectory() as d:
        for n, t in (('BuildConfig.java', frame.STUB), ('Groups.java', GROUPS), ('table.tsv', frame.table(titles))): (Path(d) / n).write_text(t, encoding='utf-8', newline='')
        javarun.run(['javac', '-d', d] + [str(p) for p in RULE] + [str(Path(d) / 'BuildConfig.java'), str(Path(d) / 'Groups.java')], check=True, capture_output=True, text=True)
        r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.Groups', str(Path(d) / 'table.tsv')], capture_output=True, text=True, check=True)
    return {l.split('|')[0]: (int(l.split('|')[1]), l.split('|')[2]) for l in r.stdout.splitlines()}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'BuildConfig.java').write_text(frame.STUB, encoding='utf-8')
            r = javarun.run(['javac', '-d', d] + [str(p) for p in RULE] + [str(Path(d) / 'BuildConfig.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', d, 'dev.nxnative.android.Fps30PlanJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)

    def test_every_profile(self):
        got = groups()
        self.assertGreater(len(got), 1000)
        for t, v in frame.SPEED.items():
            self.assertIn(t, got)
            if v == 'slow': self.assertIn(got[t][0], (5, 6), f'{t}: the setting for every game must leave a game that counts frames alone')
            else: self.assertIn(got[t][0], (1, 3), t)


class Data(unittest.TestCase):
    def test_results_name_profiles_and_their_notes(self):
        for l in read(REPO / 'peanuts/speed-at-30.tsv').splitlines():
            if not l.strip() or l.startswith('#'): continue
            c = l.split('\t')
            self.assertEqual(len(c), 3, l)
            self.assertIn(c[1], ('keeps', 'slow'), l)
            self.assertTrue((frame.GAMES / c[0] / 'README.md').is_file(), l)
            self.assertGreater(len(c[2]), 20, l)


class Wiring(unittest.TestCase):
    def test_off_by_default_and_through_the_settings_file(self):
        s = read(JAVA / 'Fps30.java')
        self.assertIn('Fps30Plan.every(sp.getBoolean(KEY, false), sp.getBoolean(KEY_ALL, false))', s)
        self.assertNotIn('getSharedPreferences', s)
        self.assertIn('Fps30.defaultRow(this)', read(JAVA / 'MainActivity.java'))
        self.assertIn('Fps30.row(a, g)', read(JAVA / 'GameSettings.java'))
        self.assertIn('Fps30.live(act, game(), on', read(JAVA / 'SidePanel.java'))

    def test_the_start_reads_it_after_the_guard_and_says_it_last(self):
        a = read(JAVA / 'GameActivity.java')
        self.assertLess(a.index('Fps30.begin(this, id, fault30)'), a.index('settingsEnv(id, pack, genv)'))
        self.assertLess(a.index('else if (cap >= 0) env.add("DM_FPS_TARGET=" + cap)'), a.index('if (Fps30.limiter(this, id)) env.add("DM_FPS_LIMIT=30")'))
        self.assertLess(a.index('ExitWatch.fault(this, id)'), a.index('ExitWatch.game(this, id, '), 'the last run\'s record is read before it is replaced')
        self.assertLess(a.index('limitWithout30 = Fps30Plan.startLimit(env'), a.index('if (Fps30.limiter(this, id)) env.add("DM_FPS_LIMIT=30")'))
        self.assertEqual(read(JAVA / 'Fps30.java').count('putBoolean(Prefs.gameKey(KEY, id)'), 1, 'a game\'s own choice is written only where the player makes it')
        self.assertIn('Fps30.stopped();', read(JAVA / 'ExitWatch.java'))

    def test_a_start_for_online_or_local_play_is_known_before_its_settings_are_read(self):
        a, s = read(JAVA / 'GameActivity.java'), read(JAVA / 'Fps30.java')
        order = [a.index(x) for x in ('PlayMode.hold(this, id, overlay', 'PlayMode.lines(this, id, LinkPlay.env(this, id))', 'Fps30.others(this, Fps30Plan.others(', 'settingsEnv(id, pack, env)', 'PlayMode.complete(this, env, user)')]
        self.assertEqual(order, sorted(order))
        self.assertEqual(s.count('int every = now(c);'), 2, 'the cap and the limiter ask the same')
        self.assertIn('if (!others && dev.peanuts.local.LocalStart.active())', s, 'an ordinary start whose game goes into a room later')

    def test_nothing_new_in_a_report(self):
        for l in read(JAVA / 'SettingKeys.java').splitlines():
            if '"fps30' in l: self.assertRegex(l, r', R, "')

    def test_all_games_warns_before_it_is_set(self):
        s = read(JAVA / 'Fps30.java')
        self.assertIn('setMessage(WARN).setPositiveButton(USE, (x, y) -> set.run())', s)
        self.assertIn('if (w != Fps30Plan.EVERY || every(a) == w) { set.run(); return; }', s)

    def test_the_lines_are_in_every_language(self):
        """Every table there is. Vietnamese and Russian come with another branch: their lines wait in tools/i18n/fps30_vi_ru.tsv until the join puts them in the two tables"""
        s = read(JAVA / 'Fps30.java')
        lines = re.findall(r'\b(?:TITLE|TITLE_ALL|ON|OFF|KEEPS|UNKNOWN|SLOW|ALL_NOTE|WARN|USE|FIRST|TURN_OFF|OTHERS|CLOSED|STAY_OFF|TOO_SLOW) = "([^"]+)"', s)
        lines += re.findall(r'"([^"]+)"', re.search(r'NAMES = \{([^}]*)\}', s).group(1))
        self.assertEqual(len(lines), 19)
        tables = sorted((REPO / 'android/app/src/main/assets/3decker-nx/i18n').glob('*.tsv'))
        self.assertGreaterEqual(len(tables), 7)
        for f in tables:
            table = dict(x.split('\t')[:2] for x in read(f).splitlines() if x.count('\t'))
            for t in lines: self.assertTrue(table.get(t), f'{f.stem}: {t} (vi and ru: tools/i18n/fps30_vi_ru.tsv)')
        wait = REPO / 'tools/i18n/fps30_vi_ru.tsv'
        if wait.is_file():
            rows = [x.split('\t') for x in read(wait).splitlines() if x and not x.startswith('#')]
            self.assertTrue(all(len(r) == 3 and all(r) for r in rows))
            self.assertEqual({r[0] for r in rows} | {'Off', 'All games', 'Use it', 'Turn it off'}, set(lines))


if __name__ == '__main__':
    if sys.argv[1:] == ['groups']:
        names = {1: 'its list has 30, right speed', 2: 'its list has 30, speed not known', 3: 'limiter, keeps its speed', 4: 'limiter, not known', 5: 'limiter, slow', 6: 'its list has 30, slow'}
        g = groups()
        for side, pick in (('Switch 1', '01'), ('Switch 2', '04')):
            for k, w in names.items(): print(side, k, w, sum(v[0] == k for t, v in g.items() if t.startswith(pick)))
        print('a profile fps_target and no 30 known before a run:', sum(v[1] == 'target' for v in g.values()), 'by kind', {k: sum(v == (k, 'target') for v in g.values()) for k in names})
    else: unittest.main()
