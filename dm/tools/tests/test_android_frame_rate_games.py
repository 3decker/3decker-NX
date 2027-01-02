"""The frame rate caps every release game offers (peanuts/release-titles.txt), pinned: each profile's game.tsv turned into the launcher's profile columns the way
android/app/build.gradle does (checked against build.gradle's own closures when Gradle's Groovy is at hand), parsed by Profile.java and passed through FrameRateCaps.java,
the policy Game settings, the in-game panel, the stats page and adb share (Prefs.offeredCaps). Before a first run and before Prepare: the fps_target list from the profile
alone (FrameRateCaps.startRates with no pack), Game owned alone unless every main has an fps_lock row of a rate kind; Prepare's main.fixups.tsv and a run add the
rest (GitHub issue #2238). From the fps cap audit (pn-build/fps-cap-audit.md, 2026-11-24): B1 opt-in present pacing up to 60, B3 the profile's
fps_target as the default, B4 a frame step only from a FRAME_STEP the patches define, B5 caps above 60 only on a display that shows them, 40 and 45 where engine rows hold them."""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
GRADLE = REPO / 'android/app/build.gradle'
GAMES = REPO / 'dm/games'
VSYNC_KINDS = {'vsyncs_i32', 'min_vsyncs_i32', 'extra_vsyncs_u8', 'mode_u32', 'ticks_u32', 'interval_i32', 'interval_mode_u32', 'nrs_mode_u8', 'nrs_online_u8', 'nrs_skip_u32', 'nrs_state_u32'}   # build.gradle vsyncKinds (ticks_u32 presents in whole vsyncs)
STUB = 'package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_PROFILES = ""; }\n'
HARNESS = r'''package dev.nxnative.android;
import java.nio.file.*;
import java.util.*;
public class FrameRateGames {
    static String word(int v, boolean limited) { return limited ? (v == -2 ? "own" : v == 0 ? "60" : String.valueOf(v)) : (v == 0 ? "own" : String.valueOf(v)); }
    static String list(int[] menu, int[] offered, boolean limited) {
        StringBuilder b = new StringBuilder();
        for (int v : menu) if (FrameRateCaps.contains(offered, v)) b.append(b.length() > 0 ? "," : "").append(word(v, limited));
        return b.toString();
    }
    public static void main(String[] a) throws Exception {
        for (Profile p : Profile.parse(new String(Files.readAllBytes(Paths.get(a[0])), "UTF-8"))) {
            boolean lim = FrameRateCaps.limited(p);
            StringBuilder out = new StringBuilder(p.titleId).append('|').append(lim ? "limit" : "target").append('|').append(FrameRateCaps.steps(p) ? "steps" : "-");
            for (int hz : new int[] {60, 90, 120}) {
                int[] offered = lim ? FrameRateCaps.paceOffered(p, hz) : FrameRateCaps.targetCaps(p, FrameRateCaps.startRates(p, null));
                out.append('|').append(list(lim ? FrameRateCaps.menu() : FrameRateCaps.targetMenu(), offered, lim));
            }
            int d = FrameRateCaps.targetDefault(p, null);
            out.append('|').append(lim ? "-" : d < 0 ? "profile " + p.fpsTarget : String.valueOf(d));
            out.append('|').append(FrameRateCaps.above60(lim ? FrameRateCaps.paceOffered(p, 120) : new int[0]) ? "high" : "-");
            System.out.println(out);
        }
    }
}
'''

# Per release game: list (frame limit list "limit", fps_target list "target"), Hold 60 fps row, the caps on a 60 Hz / 90 Hz / 120 Hz display, the fps_target list's default
# with no choice and no main screen cap set ("profile N": the profile's own target), whether "Above 60 fps is experimental" shows on a 120 Hz display


def rows(t, key):
    p = GAMES / t / 'game.tsv'
    if not p.is_file(): return []
    return [l.rstrip('\n').split('\t') for l in p.read_text(encoding='utf-8').splitlines() if l.startswith(key + '\t')]


def lock_kinds():
    """{main build: [kind, ...]} of every profile's fps_lock rows (build.gradle lockKinds)"""
    kinds = {}
    for t in sorted(p.parent.name for p in GAMES.glob('*/game.tsv')):
        for c in rows(t, 'fps_lock'):
            if len(c) > 2: kinds.setdefault(c[1].strip(), []).append(c[2].strip())
    return kinds


def columns(t, kinds):
    """The frame rate columns of t's BuildConfig.NX_PROFILES line, as build.gradle writes them: {column index: value}"""
    def one(k):
        rs = rows(t, k)
        return rs[0][1].strip() if rs and len(rs[0]) > 1 else ''
    fl = one('fps_limit')
    ft = rows(t, 'fps_target')
    pp, pt = GAMES / t / 'patches.py', GAMES / t / 'patches.tsv'
    text = pp.read_text(encoding='utf-8', errors='replace') if pp.is_file() else ''
    table = pt.read_text(encoding='utf-8', errors='replace') if pt.is_file() else ''
    stub = re.search(r'(?m)^\s*FRAME_STEP\s*=', text) is not None or re.search(r'(?m)^step_(put|reloc_site)\t', table) is not None   # as build.gradle stepsOf
    steps = bool(rows(t, 'fps_steps')) or (bool(ft) and len(ft[0]) > 1 and ft[0][1].strip() != '0' and stub)
    only = [w for r in rows(t, 'android_builds') for v in r[1:] for w in v.split()]
    mains = [next((x[5:] for x in c[3:] if x.startswith('main=')), None) for c in rows(t, 'build') if not only or c[1].strip() in only]
    mains = [m for m in mains if m]
    rates = '40,45' if mains and all(any(k not in VSYNC_KINDS for k in kinds.get(m, [])) for m in mains) else ''
    target = one('fps_target')
    return {13: '1' if rows(t, 'fps_decouple') else '', 15: '' if fl in ('', '0') else fl, 17: '1' if rows(t, 'fps_limit_present') else '', 18: '1' if steps else '',
            31: one('fps_limit_max'), 32: ';'.join(','.join(c[1:6]) for c in rows(t, 'fpslocker') + rows(t, 'fps_memory')),
            33: ';'.join(','.join(c[1:5]) for c in rows(t, 'fpslocker_plan') + rows(t, 'fps_plan')), 34: one('fps_limit_min'), 35: one('fps_modes'),
            36: ';'.join(','.join(c[1:5]) for c in rows(t, 'fps_plan_120')), 37: '1' if rows(t, 'fps_step_elapsed') else '', 38: '1' if rows(t, 'fps_owned_default') else '',
            41: target if re.fullmatch(r'[1-9][0-9]*', target) else '', 42: rates, 54: ';'.join(','.join(c[1:7]) for c in rows(t, 'fps_lock')), 60: ' '.join(rows(t, 'fps_own_rate')[0][1:3]) if rows(t, 'fps_own_rate') else '', 61: speed30(t), 55: ';'.join(','.join(c[1:6]) for c in rows(t, 'drs_floor'))}


SPEED = dict(l.split('\t')[:2] for l in (REPO / 'peanuts/speed-at-30.tsv').read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#'))


def speed30(t):
    """build.gradle speed30Of"""
    shown = any(len(r) > 1 and r[1].strip() == 'display' for r in rows(t, 'present_interval'))
    return SPEED.get(t) or ('keeps' if shown and not any(rows(t, k) for k in ('fps_limit_present', 'fpslocker', 'fps_memory', 'fpslocker_plan', 'fps_plan', 'fps_plan_120', 'fps_modes')) else '')


def release():
    return [t for t in (REPO / 'peanuts/release-titles.txt').read_text(encoding='utf-8').split() if t.strip()]


def table(titles):
    kinds = lock_kinds()
    out = []
    for t in titles:
        c = ['' for _ in range(62)]
        c[0], c[1], c[2] = t, t, '0'
        for k, v in columns(t, kinds).items(): c[k] = v
        out.append('\t'.join(c))
    return '\n'.join(out)


def run_harness(titles):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'BuildConfig.java').write_text(STUB, encoding='utf-8', newline='')
        (Path(d) / 'FrameRateGames.java').write_text(HARNESS, encoding='utf-8', newline='')
        (Path(d) / 'table.tsv').write_text(table(titles), encoding='utf-8', newline='')
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, str(JAVA / 'Profile.java'), str(JAVA / 'FrameRateCaps.java'), str(JAVA / 'FrameCap.java'), str(Path(d) / 'BuildConfig.java'), str(Path(d) / 'FrameRateGames.java')],
                       check=True, capture_output=True, text=True)
        r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.FrameRateGames', str(Path(d) / 'table.tsv')], capture_output=True, text=True, check=True)
        return {l.split('|')[0]: tuple(l.split('|')[1:]) for l in r.stdout.splitlines()}


def groovy_jar():
    found = sorted(glob.glob(os.path.expanduser('~/.gradle/wrapper/dists/gradle-*/*/gradle-*/lib/groovy-3*.jar')))
    found = [f for f in found if re.search(r'/groovy-3[0-9.]*\.jar$', f)]
    return found[-1] if found else None


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'needs a JDK')
class ReleaseGameCaps(unittest.TestCase):
    def test_every_release_game_offers_its_pinned_caps(self):
        got = run_harness(release())
        self.assertEqual(sorted(got), sorted(release()))
        for t in release():
            with self.subTest(game=t, name=EXPECTED[t][0]):
                self.assertEqual(got[t], EXPECTED[t][1:])

    def test_must_haves_where_the_game_holds_them(self):
        """30 and 60 on every game whose list has more than Game owned, unless its profile names the rates (fps_modes: Mega Man 11 runs slow under 60);
        a profile whose fps_limit_max is under 60 (Life is Strange Remastered, LOLLIPOP CHAINSAW RePOP: 30) offers 30 and nothing above its maximum"""
        got = run_harness(release())
        for t, v in got.items():
            caps = v[3].split(',')
            if caps != ['own'] and not rows(t, 'fps_modes'):
                with self.subTest(game=t):
                    self.assertIn('30', caps)
                    most = [int(r[1]) for r in rows(t, 'fps_limit_max') if len(r) > 1 and r[1].strip().isdigit()]
                    if most and most[0] < 60: self.assertTrue(all(int(c) <= most[0] for c in caps if c.isdigit()), (caps, most))
                    else: self.assertIn('60', caps)

    def test_b1_present_pacing_profiles_reach_the_frame_limit_list(self):
        got = run_harness(release())
        for t in release():
            if rows(t, 'fps_limit_present'):
                with self.subTest(game=t):
                    self.assertEqual(got[t][0], 'limit')
                    self.assertTrue(got[t][3].startswith('own,'))

    def test_b4_only_a_defined_frame_step_gives_hold_60(self):
        """Hold 60 fps (Prefs.steps): Age of Calamity only. Link's Awakening's patches.py names FRAME_STEP in its header comment only (it had the row, doing nothing);
        Astral Chain, Breath of the Wild, Metroid Dread and Tears of the Kingdom define a frame step but step by elapsed time or a clock plan"""
        got = run_harness(release())
        # PEANUTS: Paper Mario: The Thousand-Year Door defines a frame step too (its patches.py FRAME_STEP, on the release list 2026-12-01)
        self.assertEqual(sorted(t for t, v in got.items() if v[1] == 'steps'), ['01002B00111A2000', '01004AB00A260000', '0100A3900C3E2000', '0100ECD018EBE000'])   # 3DECKER-NX 1.7.1: DARK SOULS: REMASTERED and Paper Mario: The Origami King join the list, both with a frame step
        kinds = lock_kinds()
        # PEANUTS: plus Paper Mario: The Thousand-Year Door (frame step, 2026-12-01)
        self.assertEqual(sorted(t for t in release() if columns(t, kinds)[18] == '1'),
                         sorted(['01002B00111A2000', '01004AB00A260000', '0100A3900C3E2000', '01007300020FA000', '01007EF00011E000', '010093801237C000', '0100ECD018EBE000', '0100F2C0115B6000']))

    def test_b5_nothing_above_the_display(self):
        got = run_harness(release())
        for t, v in got.items():
            with self.subTest(game=t):
                self.assertFalse({'90', '120'} & set(v[2].split(',')))
                self.assertNotIn('120', v[3].split(','))

    @unittest.skipUnless(groovy_jar(), "needs Gradle's Groovy (~/.gradle/wrapper/dists)")
    def test_columns_match_build_gradle(self):
        """The emulation above against build.gradle's own closures, run by Groovy, for every release game"""
        src = GRADLE.read_text(encoding='utf-8').splitlines()
        names = ['tsvRows', 'androidBuildsOf', 'decoupleOf', 'fpsLimitOf', 'fpsLimitMaxOf', 'fpsLockerOf', 'fpsLimitMinOf', 'fpsModesOf', 'fpsOwnRateOf', 'fpsPlan120Of', 'fpsLockerPlanOf',
                 'presentOnlyOf', 'stepsOf', 'fpsTargetOf', 'lockKinds', 'vsyncKinds', 'fpsRatesOf', 'fpsLockOf', 'drsFloorOf', 'speedAt30', 'speed30Of']
        picked = []
        for n in names:
            i = next(k for k, l in enumerate(src) if l.startswith('def ' + n + ' '))
            if src[i].split('   //')[0].rstrip().endswith(('->', '{')):   # 3DECKER-NX: a note may follow the arrow
                j = next(k for k in range(i + 1, len(src)) if src[k] == '}')
                picked += src[i:j + 1]
            else:
                picked.append(src[i])
        cols = {13: 'decoupleOf', 15: 'fpsLimitOf', 17: 'presentOnlyOf', 18: 'stepsOf', 31: 'fpsLimitMaxOf', 32: 'fpsLockerOf', 33: 'fpsLockerPlanOf', 34: 'fpsLimitMinOf',
                35: 'fpsModesOf', 36: 'fpsPlan120Of', 41: 'fpsTargetOf', 42: 'fpsRatesOf', 54: 'fpsLockOf', 55: 'drsFloorOf', 60: 'fpsOwnRateOf', 61: 'speed30Of'}
        script = ['class GradleException extends RuntimeException { GradleException(String m) { super(m) } }', f'def repo = new File({str(REPO)!r})'] + picked
        script.append('args.each { g -> println(([g] + [' + ', '.join(f'{f}(g)' for f in cols.values()) + "]).join('|')) }")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'cols.groovy').write_text('\n'.join(script).replace("'" + str(REPO) + "'", '"' + str(REPO) + '"'), encoding='utf-8', newline='')
            r = javarun.run(['java', '-cp', groovy_jar(), 'groovy.ui.GroovyMain', str(Path(d) / 'cols.groovy')] + release(), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        kinds = lock_kinds()
        for line in r.stdout.splitlines():
            f = line.split('|')
            mine = columns(f[0], kinds)
            with self.subTest(game=f[0]):
                self.assertEqual(f[1:], [mine[k] for k in cols])


OWN = """package dev.nxnative.android;
public final class OwnRate {
    public static void main(String[] a) throws Exception {
        for (Profile p : Profile.parse(new String(java.nio.file.Files.readAllBytes(java.nio.file.Paths.get(a[0])), "UTF-8"))) {
            StringBuilder s = new StringBuilder(p.titleId);
            for (int v : new int[] {-2, 20, 30, 40, 45, 0})
                s.append('|').append(v).append(FrameRateCaps.owned(p, v) ? " own" : " plan").append(FrameRateCaps.mayClose(p, v) != null ? " warns" : "").append(p.fpsRestart(-2, v) ? " restart" : "")
                 .append(p.fpsModes.isEmpty() ? "" : " kept=" + p.fpsMode(v));
            System.out.println(s);
        }
    }
}
"""
SHIPPED_30 = ('01006E001823C000', '0100C9302832C000', '0100D680194B2000')   # Sonic Racing CrossWorlds, K-Pop Rising, Pikmin 2: 30 by name, and nothing to warn of
STORM = ('01005A20190A6000', '0100D010190A8000', '0100D2D0190A4000', '0100FA10190A0000')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'needs a JDK')
class OwnRate(unittest.TestCase):
    """3DECKER-NX: fps_own_rate: a cap of 30 starts the game's own code, without the plan; only STORM CONNECTIONS warns (may_close). Every other game with a plan is as before"""
    def rows(self):
        plans = sorted(p.parent.name for p in GAMES.glob('*/game.tsv') if rows(p.parent.name, 'fpslocker_plan') or rows(p.parent.name, 'fps_plan') or rows(p.parent.name, 'fpslocker'))
        with tempfile.TemporaryDirectory() as d:
            for n, t in (('BuildConfig.java', STUB), ('OwnRate.java', OWN), ('table.tsv', table(plans))): (Path(d) / n).write_text(t, encoding='utf-8', newline='')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', d] + [str(JAVA / n) for n in ('Profile.java', 'FrameRateCaps.java', 'FrameCap.java')] + [str(Path(d) / 'BuildConfig.java'), str(Path(d) / 'OwnRate.java')],
                        check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.OwnRate', str(Path(d) / 'table.tsv')], capture_output=True, text=True, check=True)
        got = {l.split('|')[0]: l.split('|')[1:] for l in r.stdout.splitlines()}
        self.assertEqual(sorted(got), plans)
        return got

    def test_thirty_is_the_games_own_rate_in_these_profiles_alone(self):
        got = self.rows()
        self.assertGreater(len(got), 20)
        for t in STORM:
            self.assertEqual(got[t], ['-2 own kept=-2', '20 plan warns restart kept=20', '30 own kept=30', '40 plan warns restart kept=40', '45 plan warns restart kept=45', '0 plan warns restart kept=0'], t)
        for t in SHIPPED_30:
            self.assertEqual(got[t], ['-2 own kept=-2', '20 plan restart kept=0', '30 own kept=30', '40 plan restart kept=0', '45 plan restart kept=0', '0 plan restart kept=0'], t)
        for t in sorted(set(got) - set(STORM) - set(SHIPPED_30)):
            self.assertEqual([' '.join(w for w in c.split() if not w.startswith('kept=')) for c in got[t]], ['-2 own'] + [f'{v} plan restart' for v in (20, 30, 40, 45, 0)], t)
        self.assertEqual(sorted(p.parent.name for p in GAMES.glob('*/game.tsv') if rows(p.parent.name, 'fps_own_rate')), sorted(STORM + SHIPPED_30))
        self.assertEqual(sorted(p.parent.name for p in GAMES.glob('*/game.tsv') for r in rows(p.parent.name, 'fps_own_rate') if 'may_close' in r), sorted(STORM))

    def test_the_start_and_the_screens_ask_the_profile(self):
        act = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('gameOwnedAtStart = !hasFpsPlan || Prefs.limited(id) && FrameRateCaps.owned(prof, fpsModeAtStart);', act)
        self.assertNotIn('(v == FrameRateCaps.GAME_OWNED) != gameOwnedAtStart()', act, 'a saved 30 would ask for a restart for ever')
        for n in ('GameActivity', 'GameSettings', 'SidePanel'): self.assertIn('FrameRateCaps.mayClose(', (JAVA / f'{n}.java').read_text(encoding='utf-8'), n)

    def test_a_pack_of_one_version_of_the_game(self):
        """3DECKER-NX: Profile.madeOf (remake_before <app version>@<game version>): by main, whole or its first 16 digits"""
        code = """package dev.nxnative.android;
public class MadeOf {
    public static void main(String[] a) {
        Profile p = new Profile("0100C49025D3E000", "x", 0, "", "0 main=aaaaaaaaaaaaaaaa;655360 main=731ae9feaa0c8856 sdk=bb", "", "");
        for (String s : new String[] {"main=731AE9FEAA0C8856657F5123951CF2D2", "main=464512b32a94dd3b6517a5b5d711d0d0", "sdk=bb", "main="}) System.out.print(p.madeOf(655360, java.util.List.of(s)) + " ");
        System.out.println(p.madeOf(7, java.util.List.of("main=731ae9feaa0c8856")));
    }
}
"""
        with tempfile.TemporaryDirectory() as d:
            for n, t in (('BuildConfig.java', STUB), ('MadeOf.java', code)): (Path(d) / n).write_text(t, encoding='utf-8', newline='')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', d] + [str(JAVA / n) for n in ('Profile.java', 'FrameRateCaps.java', 'FrameCap.java')] + [str(Path(d) / 'BuildConfig.java'), str(Path(d) / 'MadeOf.java')], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.MadeOf'], capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split(), ['true', 'false', 'false', 'false', 'false'])

    def test_a_kit_row_keeps_may_close(self):
        self.assertIn('r[60] = joined("fps_own_rate");', (REPO / 'android/app/src/main/java/dev/peanuts/build/KitRow.java').read_text(encoding='utf-8'))

    def test_the_line_is_in_the_seven_languages(self):
        line = re.search(r'MAY_CLOSE = "([^"]+)"', (JAVA / 'FrameRateCaps.java').read_text(encoding='utf-8')).group(1)
        for l in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            table_ = dict(x.split('\t')[:2] for x in (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{l}.tsv').read_text(encoding='utf-8').splitlines() if x.count('\t'))
            self.assertTrue(table_.get(line), l)
            self.assertIn(table_['Game owned'], table_[line], f'{l}: names the choice as the list does')


EXPECTED = {
    '0100000000010000': ('Super Mario Odyssey', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100000011D90000': ('Pokémon Brilliant Diamond', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '010015100B514000': ('Super Mario Bros. Wonder', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100152000022000': ('Mario Kart 8 Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010018E011D92000': ('Pokémon Shining Pearl', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '01001B300B9BE000': ('Diablo III: Eternal Collection', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01001F5010DFA000': ('Pokémon Legends: Arceus', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010028600EBDA000': ("Super Mario 3D World + Bowser's Fury", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002DA013484000': ('The Legend of Zelda: Skyward Sword HD', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01003E601E324000': ('DRAGON QUEST III HD-2D Remake', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100453019AA8000': ('Xenoblade Chronicles X: Definitive Edition', 'limit', '-', 'own,60,30', 'own,60,30', 'own,120,60,30', '-', 'high'),
    '01004D300C5AE000': ('Kirby and the Forgotten Land', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010051F0207B2000': ('Tomodachi Life: Living the Dream', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005270232F2000': ('OCTOPATH TRAVELER 0', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010055D009F78000': ('Fire Emblem: Three Houses', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01005CA01580E000': ('Persona 5 Royal', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100606026F12000': ('FINAL FANTASY RESONANCE', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010069401ADB8000': ('Unicorn Overlord', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01006B601380E000': ("Kirby's Return to Dream Land Deluxe", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006BB00C6F0000': ("The Legend of Zelda: Link's Awakening", 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01006F8002326000': ('Animal Crossing: New Horizons', 'limit', '-', 'own,60', 'own,60', 'own,60', '-', '-'),   # PEANUTS: Game owned or the 60 fps variant (speedfix60)
    '01007300020FA000': ('Astral Chain', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01007EF00011E000': ('The Legend of Zelda: Breath of the Wild', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01008CF01BAAC000': ('The Legend of Zelda: Echoes of Wisdom', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01008DB008C2C000': ('Pokémon Shield', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010093801237C000': ('Metroid Dread', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01009720213B0000': ('Captain Tsubasa 2: World Fighters', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010097F018538000': ('DAVE THE DIVER', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010099A00BC1E000': ('Resident Evil 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A0F00DA68000': ('Monster Sanctuary', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A6301214E000': ('Fire Emblem Engage', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '0100ABF008968000': ('Pokémon Sword', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100AD80208A8000': ('Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles 2', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100B63016916000': ('My Time at Sandrock', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100B8E016F76000': ('NieR:Automata The End of YoRHa Edition (Asian release)', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    '0100BA4026E94000': ("Castlevania: Belmont's Curse", 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),   # PEANUTS: fps_limit 60, fps_limit_min 30
    '0100C2901153C000': ('Yoru, Tomosu', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C49025D3E000': ('EA Sports FC 27', 'target', '-', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'profile 30', '-'),
    '0100C510166F0000': ('Chained Echoes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCA0064A6000': ("Luigi's Mansion 3", 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F2C0115B6000': ('The Legend of Zelda: Tears of the Kingdom', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F43008C44000': ('Pokémon Legends: Z-A', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F9F00C696000': ('Crash Team Racing Nitro-Fueled', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100DAE01E4C8000': ('STORY OF SEASONS: Grand Bazaar', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01006AE02236C000': ('Double Dragon Revive', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01007A2027548000': ('Trails in the Sky 2nd Chapter', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010035F022078000': ('DRAGON BALL: Sparking! ZERO', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),   # 3DECKER-NX: 30 on 2.0.76 (FPSLocker rows); 1.0.0 gets own,60 (Profile.fpsModesBelow60)
    '0100A3D008C5C000': ('Pokémon Scarlet', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01008F6008C5E000': ('Pokémon Violet', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010051C0134F8000': ('DRAGON BALL Z: KAKAROT + A NEW POWER AWAKENS SET', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01008BC024FDE000': ('STEINS;GATE RE:BOOT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002B00111A2000': ('Hyrule Warriors: Age of Calamity', 'limit', 'steps', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01002C9022770000': ('Trails in the Sky 1st Chapter', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01006000040C2000': ("Yoshi's Crafted World", 'limit', '-', 'own,60,45,30,20', 'own,60,45,30,20', 'own,60,45,30,20', '-', '-'),
    '0100DE501433A000': ('Tetris Effect: Connected', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F4300BF2C000': ('New Pokémon Snap', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010062E01FE0C000': ('Digimon Story Time Stranger', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F7E00C70E000': ('Hogwarts Legacy', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010065301A2E0000': ('Star Ocean The Second Story R', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '010075101EF84000': ('Stray', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01003FC01670C000': ('13 Sentinels: Aegis Rim', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009BF0072D4000': ('Captain Toad: Treasure Tracker', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100300012F2A000': ('Advance Wars 1+2: Re-Boot Camp', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '0100755017EE0000': ('FANTASY LIFE i: The Girl Who Steals Time', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010003F003A34000': ("Pokémon: Let's Go, Pikachu!", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100187003A36000': ("Pokémon: Let's Go, Eevee!", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F9D023176000': ('Viewfinder', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089B01AB44000': ('SPY×ANYA: Operation Memories', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BC0018138000': ('Super Mario RPG', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100563010E0C000': ('WarioWare: Get It Together!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100739018020000': ('LEGO 2K Drive', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010085500130A000': ('LEGO CITY UNDERCOVER', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01006F600FFC8000': ('LEGO MARVEL Super Heroes', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100A7C01B792000': ('Minecraft Dungeons II', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01003D100E9C6000': ('The Witcher 3: Wild Hunt — Complete Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01003D200BAA2000': ('Pokémon Mystery Dungeon: Rescue Team DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: the eleven games on the 0.1.9 release list (2026-11-27)
    '01008FE00E2F6000': ('One Piece: Pirate Warriors 4', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100EB100AB42000': ('FINAL FANTASY XII THE ZODIAC AGE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000EA014150000': ('FINAL FANTASY (Pixel Remaster)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C5000F294000': ('Battle Brothers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010093C0215B4000': ('The Hundred Line -Last Defense Academy-', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100A9D01C446000': ('DRAGON QUEST VII Reimagined', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01008C0016544000': ('Sea of Stars', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),   # PEANUTS: #937, present pacing, fps_limit 60, 30 to 120
    '01001BB01E8E2000': ('FANTASIAN Neo Dimension', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004BC0166CC000': ('CRISIS CORE –FINAL FANTASY VII– REUNION', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ACD0163D0000': ('Batman: Arkham Knight', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010057D006492000': ('OCTOPATH TRAVELER', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),   # PEANUTS: #886, the Warehouse t.MaxFPS row, fps_limit 60, 30 to 60
    # PEANUTS: Xenoblade Chronicles 2 and 3 on the 0.1.10 release list (2026-11-27)
    '0100E95004038000': ('Xenoblade Chronicles 2', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010074F013262000': ('Xenoblade Chronicles 3', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    # PEANUTS: Cult of the Lamb, Super Smash Bros. Ultimate and OCTOPATH TRAVELER II on the 0.1.10 release list (2026-11-28)
    '01002E7016C46000': ('Cult of the Lamb', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006A800016E000': ('Super Smash Bros. Ultimate', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A3501946E000': ('OCTOPATH TRAVELER II', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    # PEANUTS: THE HOUSE OF THE DEAD: Remake and 2: Remake, and Trails through Daybreak II on the 0.1.10 release list (2026-11-28)
    '010088401495E000': ('THE HOUSE OF THE DEAD: Remake', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007A3024D10000': ('THE HOUSE OF THE DEAD 2: Remake', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F6701FED4000': ('The Legend of Heroes: Trails through Daybreak II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: Resident Evil 6, Ōkami HD, MotoGP 25, Bluey: The Videogame, DRAGON BALL FIGHTERZ and Crash Bandicoot N. Sane Trilogy on the 0.1.10 release list (2026-11-29)
    '01002A000CD48000': ('Resident Evil 6', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100276009872000': ('Ōkami HD', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C7021024000': ('MotoGP 25', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008C2019598000': ('Bluey: The Videogame', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A250097F0000': ('DRAGON BALL FIGHTERZ', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D1B006744000': ('Crash Bandicoot N. Sane Trilogy', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    # PEANUTS: NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (EU and US releases), Mega Man Star Force Legacy Collection and Untitled Goose Game on the 0.1.10 release list (2026-11-29)
    '01005A20190A6000': ('NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100D2D0190A4000': ('NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (US release)', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100C99024EDE000': ('Mega Man Star Force Legacy Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082400BCC6000': ('Untitled Goose Game', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    # PEANUTS: Kirby Star Allies, Bayonetta 3 and Xenoblade Chronicles: Definitive Edition on the 0.1.10 release list (2026-11-29)
    '01007E3006DDA000': ('Kirby Star Allies', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '01004A4010FEA000': ('Bayonetta 3', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100FF500E34A000': ('Xenoblade Chronicles: Definitive Edition', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    # PEANUTS: Bayonetta, Bayonetta 2 and Dead Cells on the 0.1.10 release list (2026-11-30)
    '010076F0049A2000': ('Bayonetta', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007960049A0000': ('Bayonetta 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100646009FBE000': ('Dead Cells', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: SHIN MEGAMI TENSEI V: Vengeance on the 0.1.10 release list (2026-11-30)
    '010069C01AB82000': ('SHIN MEGAMI TENSEI V: Vengeance', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    # PEANUTS: Hollow Knight and Hollow Knight: Silksong on the 0.1.10 release list (2026-11-30)
    '0100633007D48000': ('Hollow Knight', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '010013C00E930000': ('Hollow Knight: Silksong', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    # PEANUTS: twelve games, Mega Man 11 to Hades, on the 0.1.10 release list (2026-11-30)
    # PEANUTS: Mega Man 11 offers Game owned and 60 only (fps_modes 60): a 30 cap ran it slow on the AYN Thor (2026-11-30)
    '0100B0C0086B0000': ('Mega Man 11', 'limit', '-', 'own,60', 'own,60', 'own,60', '-', '-'),
    '01008DD013200000': ('Ori and the Will of the Wisps', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '0100C8E01DD16000': ('Europa', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01007C600EB42000': ('No More Heroes 3', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100149019460000': ('Master Detective Archives: RAIN CODE', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100EAE010560000': ('Captain Tsubasa: Rise of New Champions', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100DCD01F306000': ('Mina the Hollower', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    '0100D9601A994000': ('One Piece Odyssey Deluxe Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010021C000B6A000': ('The Binding of Isaac: Afterbirth+', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '0100713016CCC000': ('AI: THE SOMNIUM FILES - nirvanA Initiative', 'limit', '-', 'own,60', 'own,60', 'own,60', '-', '-'),
    '01006C300E9F0000': ('DRAGON QUEST XI S', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100535012974000': ('Hades', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    # PEANUTS: ten games on the 0.1.10 release list (2026-12-01)
    '010012101468C000': ('Metroid Prime Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100189018E56000': ('GrimGrimoire OnceMore', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010060A00B53C000': ('Broforce', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006D0017F7A000': ('Mario & Luigi: Brothership', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010086A022444000': ('BALL x PIT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008BA02525A000': ('Dispatch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009D901BC56000': ('Donkey Kong Country Returns HD', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B8A026F14000': ('FINAL FANTASY RESONANCE (Asian release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100B98019068000': ('Pepper Grinder', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CAC01C2E4000': ("Mighty Morphin Power Rangers: Rita's Rewind", 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: ten more games on the 0.1.10 release list (2026-12-01)
    '0100ECD018EBE000': ('Paper Mario: The Thousand-Year Door', 'limit', 'steps', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100CC80140F8000': ('TRIANGLE STRATEGY', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01009CC00C97C000': ('DEAD OR ALIVE Xtreme 3 Scarlet', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9302832C000': ('K-Pop Rising - Dream to Shine', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100C9600A88E000': ('PICROSS S2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC30133EC000': ('PICROSS S5', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002CE017D26000': ('PICROSS S8', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BA0003EEA000': ('PICROSS S', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C250115DC000': ('PICROSS S4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010025901432A000': ('PICROSS S6', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: five more games on the 0.1.10 release list (2026-12-01)
    '010079200D330000': ('PICROSS S3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009B2016104000': ('PICROSS S7', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010021A0197BA000': ('PICROSS S9', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089701567A000': ('PICROSS S GENESIS & Master System edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F8D01A06E000': ('ASTLIBRA Revision', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: Hades II and Tiebreak on the 0.1.10 release list (2026-12-02)
    '0100A00019DE0000': ('Hades II', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010008301AA96000': ('Tiebreak: Official Game of the ATP and WTA', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    # PEANUTS: fourteen games on the 0.2.0 release list (2026-12-09)
    '010008C00B2F2000': ('Steven Universe: Save the Light', 'limit', '-', 'own,60,30', 'own,90,60,30', 'own,120,90,60,30', '-', 'high'),
    '010012301932A000': ('Melatonin', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032B01C6F2000': ('Dreadout 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003DC0144B6000': ('Outer Wilds', 'limit', '-', 'own,60,40,30', 'own,60,40,30', 'own,60,40,30', '-', '-'),
    '0100599012F08000': ('Steven Universe: Unleash the Light', 'limit', '-', 'own,60,30', 'own,90,60,30', 'own,120,90,60,30', '-', 'high'),
    '010073700E412000': ('Doraemon Story of Seasons', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089D018D18000': ('We Love Katamari REROLL + Royal Reverie', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009B50139A8000': ('Doraemon Story of Seasons - Friends of the Great Kingdom', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100BDF0197C8000': ('Once Upon a Katamari', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D2D009028000': ('INSIDE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D7000C2C6000': ('Katamari Damacy REROLL', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DA801624E000': ('TUNIC', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100DBF01000A000': ('Burnout Paradise Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ED400EEC2000': ('Story of Seasons: Friends of Mineral Town', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: FINAL FANTASY TACTICS - The Ivalice Chronicles, INAZUMA ELEVEN: Victory Road on the 0.2.0 release list (2026-12-10)
    '010038B015560000': ('FINAL FANTASY TACTICS - The Ivalice Chronicles', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B36008F90000': ('INAZUMA ELEVEN: Victory Road', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    # Professor Layton and the New World of Steam on the 0.2.0 release list (2026-12-10): time-based, display pacing
    '01007E301AA90000': ('Professor Layton and the New World of Steam', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    # Brotato, Iconoclasts, Inscryption, Is This Seat Taken?, Crash Bandicoot 4, Story of Seasons: A Wonderful Life, Ori and the Blind Forest on the 0.2.0 release list (2026-12-10): Game owned
    '01002EF01A316000': ('Brotato', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BC60099FE000': ('Iconoclasts', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010027F017B12000': ('Inscryption', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B1F023E08000': ('Is This Seat Taken?', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010073401175E000': ("Crash Bandicoot 4: It's About Time", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010076801929A000': ('Story of Seasons: A Wonderful Life', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010061D00DB74000': ('Ori and the Blind Forest: Definitive Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # Eleven profiles already on dev put on the 0.2.0 release list (owner, 2026-12-10): pins as the harness computes them
    '010062B01525C000': ('Persona 4 Golden', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010067300059A000': ('Mario + Rabbids Kingdom Battle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D9F01D474000': ('Rhythm Heaven Groove', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1F0051B6000': ('Donkey Kong Country: Tropical Freeze', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B99019412000': ('Mario vs. Donkey Kong', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B04011742000': ('Monster Hunter Rise', 'target', '-', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'profile 30', '-'),   # 30 by default, 60 when picked (158805554)
    '0100D7C01F254000': ('DRAGON QUEST I & II HD-2D Remake', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100BDE00862A000': ('Mario Tennis Aces', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E870163CA000': ('Batman: Arkham Asylum', 'limit', '-', 'own,60,40,30', 'own,60,40,30', 'own,60,40,30', '-', '-'),
    '01007B102141A000': ('The Legend of Heroes: Trails beyond the Horizon', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010047000E9AA000': ('AO Tennis 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # Monster Hunter Stories 2: Wings of Ruin on the 0.2.0 release list (2026-12-10): the profile's caps 30 to 60, 30 by default
    '0100E21011446000': ('Monster Hunter Stories 2: Wings of Ruin', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    # tapionallanaire's seven games on the 0.2.0 release list (2026-12-10): each game owns its pace (NBA 2K26 and Borderlands 3 hold their profile's 30)
    '0100D560102C8000': ('BioShock Infinite: The Complete Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007820196A6000': ('Red Dead Redemption', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CBF022E18000': ('NBA 2K26', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '010006E0230AC000': ('Tales of Eternia Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009970122E4000': ('Borderlands 3 Ultimate Edition', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '010090C022978001': ('Kingdom Hearts Final Mix', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010090C022978003': ('Kingdom Hearts II Final Mix', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # PEANUTS: SONIC X SHADOW GENERATIONS on the 0.2.0 release list (2026-12-10)
    '01005EA01C0FC000': ('SONIC X SHADOW GENERATIONS', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01005EA01C0FC001': ('SONIC X SHADOW GENERATIONS - Sonic Generations', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # 3DECKER-NX: the games the fork's release list gained up to 1.6.0 (peanuts/release-titles.txt), pinned as the harness computes them (2026-12-21).
    # Life is Strange Remastered and LOLLIPOP CHAINSAW RePOP hold 30 (their profiles' fps_limit_max 30)
    '010090C022978002': ('Kingdom Hearts Re:Chain of Memories', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010090C022978004': ('Kingdom Hearts Birth by Sleep Final Mix', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010059D020C26000': ('MARVEL Cosmic Invasion', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0400245021D2C000': ('Yoshi and the Mysterious Book', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010099C022B96000': ('Super Mario Galaxy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FD8022DAA000': ('Super Mario Galaxy 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007B600D5BC000': ('Devil May Cry 3 Special Edition', 'limit', '-', 'own,60', 'own,60', 'own,60', '-', '-'),
    '01006560184E6000': ('Mortal Kombat 1', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007A3009184000': ('Princess Peach Showtime!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EA80032EA000': ('New Super Mario Bros. U Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010019A01E2F2000': ('Metroid Prime 4: Beyond', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010020D01B890000': ('Apollo Justice: Ace Attorney Trilogy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004680124E6000': ('Bloodstained: Curse of the Moon 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010063100B2C2000': ('Cytus α', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010087701B092000': ('Persona 5 Tactica', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D300C50C000': ('Super Nintendo Entertainment System – Nintendo Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D9022462000': ('The Rogue Prince of Persia', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01008F701C074000': ('Sonic Superstars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010092A0172E4000': ('It Takes Two', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010095300B6A4000': ('South Park: The Stick of Truth', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009BC00C38A000': ('The Binding of Isaac: Rebirth', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A8E016236000': ("Kirby's Dream Buffet", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AA001415E000': ('FINAL FANTASY VI', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AA201415C000': ('FINAL FANTASY V', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9C00E25C000': ('Mario Golf: Super Rush', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD701434C000': ('Twelve Minutes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ED7012DB2000': ('ROMANCE OF THE THREE KINGDOMS XIV: Diplomacy and Strategy Expansion Pack', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F28011892000': ('Overcooked! All You Can Eat', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100F4C009322000': ('Pikmin 3 Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010048701995E000': ("Luigi's Mansion 2 HD", 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010060700AC50000': ('Marvel Ultimate Alliance 3: The Black Order', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100CF5010FEC000': ('Bayonetta Origins: Cereza and the Lost Demon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C29017106000': ('LIVE A LIVE', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '01002C0008E52000': ('Tales of Vesperia: Definitive Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FD401AB0E000': ('SHIN MEGAMI TENSEI V: Vengeance (Asian release)', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100DC301186A000': ('Life is Strange Remastered', 'limit', '-', 'own,30,20', 'own,30,20', 'own,30,20', '-', '-'),
    '0100D810170D0000': ('Nine Sols', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AE0003424000': ('Shantae: Half-Genie Hero', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010097000BC10000': ('Resident Evil 0 HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009E701356A000': ('Destroy All Humans!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D39012C1A000': ('Disney Dreamlight Valley', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B12017F0A000': ('LEGO Bricktales', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010075D00E8BA000': ('Alien: Isolation', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010080001783A000': ('SD GUNDAM BATTLE ALLIANCE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100276019E96000': ('The War of Genesis: Remnants of Gray', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010015401F89E000': ('Planet of Lana II', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100DD301A686000': ('LOLLIPOP CHAINSAW RePOP', 'limit', '-', 'own,30,20', 'own,30,20', 'own,30,20', '-', '-'),
    '0100F0C011A68000': ('Tales from the Borderlands', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100D250083B4000': ('Salt and Sanctuary', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010001000EB0C000': ('Circuit Superstars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005F0017566000': ('Shin chan: Me and the Professor on Summer Vacation -The Endless Seven-Day Journey-', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01007F200B0C0000': ('Ys VIII: Lacrimosa of DANA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000F1021FB0000': ('DRAGON QUEST MONSTERS: The Withered World', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001C700873E000': ('GOD EATER 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001C8016B4E000': ('FIFA 23 Legacy Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010023301E41C000': ('Fate/stay night REMASTERED', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010026300BA4A000': ('Slay the Spire', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010027400CDC6000': ('Divinity: Original Sin 2 - Definitive Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010029D00E740000': ('DOOM 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002D4007AE0000': ('Mega Man Legacy Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010038900DFE0000': ('What Remains of Edith Finch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010042000A986000': ('DRAGON QUEST BUILDERS 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004200189F4000': ('Factorio', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010042D00D900000': ('LEGO® Star Wars™: The Skywalker Saga', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010044500C182000': ("Sid Meier's Civilization VI", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010044500CF8E000': ("Hellblade: Senua's Sacrifice", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004A600EC0A000': ('Immortals Fenyx Rising', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004B800AF5A000': ('Bloodstained: Curse of the Moon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010050F00BC1A000': ('Resident Evil', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010057A01E4D4000': ('TSUKIHIME A piece of blue glass moon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005FF002E2A000': ('Rayman Legends: Definitive Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010064800F66A000': ('Borderlands: Game of the Year Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010066101A55A000': ('Little Nightmares III', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01006DC010326000': ('BRAVELY DEFAULT Ⅱ', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010070E022546000': ('Fate/hollow ataraxia REMASTERED', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100726014352000': ('Diablo II: Resurrected', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007330027EE000': ('ULTRA STREET FIGHTER II: The Final Challengers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100777022394000': ('Cozy Land', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100801011C3E000': ('Persona 5 Strikers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100830004FB6000': ('L.A. Noire', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100853015E86000': ("No Man's Sky", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008B900DC0A000': ('FINAL FANTASY VIII Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008CB0156BC000': ('The Legend of Heroes: Trails into Reverie', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D4007A1E000': ('Outlast: Bundle of Terror', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008F2005154000': ('South Park: The Fractured but Whole', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008F4014A74000': ('UnMetal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A0800E9C4000': ('The Witcher 3: Wild Hunt — Complete Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100AB401F136000': ('Guilty Gear Strive', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BAC01E57E000': ('Ys X: Nordics', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100BF500207C000': ('Bloodstained: Ritual of the Night', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100C3601518C000': ("Sid Meier's Civilization VII", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CAA026246000': ('Warhammer Survivors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CF801776C000': ('Live A Live', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D440269E8000': ('Farming Simulator 26: Nintendo Switch Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D4900E82C000': ('Metro 2033 Redux', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D5501857E000': ("Sam & Max: The Devil's Playhouse", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D71004694000': ('Minecraft for Nintendo Switch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D800117F4000': ('Re:ZERO -Starting Life in Another World- The Prophecy of the Throne', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DE70085E8000': ('Outlast 2', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100E5D00CC0C000': ('Unravel Two', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100623017A58000': ('Alan Wake Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9A00ECE6000': ('Nintendo 64 – Nintendo Switch Online', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010049900F546000': ('Super Mario 3D All-Stars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010049900F546001': ('Super Mario 3D All-Stars: Super Mario 64', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010049900F546002': ('Super Mario 3D All-Stars: Super Mario Sunshine', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010097100EDD6000': ('Little Nightmares II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100544020572000': ('Atelier Yumia: The Alchemist of Memories & the Envisioned Land', 'target', '-', 'own', 'own', 'own', '60', '-'),
    # 3DECKER-NX 1.7.1: profiles from nx2android, and those the repository had without offering them
    '0100005027A18000': ('Graveyard Keeper 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010000E00E612000': ('Pixel Puzzle Makeout League', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100082010A4E000': ('Voxelgram', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000EE010B40000': ('Piczle Cross Adventure', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010012100E8DC000': ('PICROSS LORD OF THE NAZARICK', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100122023706000': ('PICROSS S SNK CLASSICS & NEOGEO edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001300232F4000': ('OCTOPATH TRAVELER 0 (Asian version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100147020984000': ('Piczle Cross: Rune Factory', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010015101DEF8000': ('PICROSS S NAMCO LEGENDARY edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010015F01C8EC000': ("Five Nights at Freddy's: Into the Pit", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100182014022000': ('Grand Theft Auto: Vice City – The Definitive Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010019801C616000': ('My Nonogram Waifu: Forbidden Love', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001A30155B6000': ('Piczle Puzzle & Watch Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001DC025BC4000': ('Toy Story 3 Complete Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010029600CD44000': ('Piczle Colors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002B901FA74000': ('PICROSS S Doraemon & F Characters edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002F7013224000': ('Rune Factory 5', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100304027592000': ('Urban Jungle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032F01F7CC000': ("Five Nights at Freddy's: Help Wanted 2", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010038C00EC34000': ('UNDER NIGHT IN-BIRTH Exe:Late[cl-r]', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010038E016264000': ('MEGAMAN BATTLE NETWORK LEGACY COLLECTION Vol.1', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003AE01AA76000': ('Fate/Samurai Remnant', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003AF0200B0000': ('Rune Factory: Guardians of Azuma', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003D2020ABA000': ("Picross™ : Juufuutei Raden™'s Guide for Pixel Museum", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003F201C5BA000': ('Piczle Cross: Story of Seasons', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003FD01F22E000': ('Tales of Berseria Remastered (Asian version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010043600B6A6000': ('South Park™: The Stick Of Truth™', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010043B00E1CE000': ('PictoQuest', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010045301B86C000': ('Romancing SaGa 2: Revenge of the Seven', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004B100BDA2000': ('KEMONO FRIENDS PICROSS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004C602018A000': ('PICROSS Records of The Shield Hero', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004D5023B32000': ('Atelier Ryza 2: Lost Legends & the Secret Fairy DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100505021440000': ('DRAGON QUEST VII Reimagined (Asian version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100521017B2A000': ('HARVESTELLA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100530012364000': ('Nonogram Minimal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010054A020574000': ('Atelier Yumia: The Alchemist of Memories & the Envisioned Land (Japanese version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005EF003FF2000': ('Kingdom Two Crowns', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005F900416E000': ('Pic-a-Pix Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010061501E5C4000': ('Picross -LogiartGrimoire-', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010065500C980000': ('Pic-a-Pix Pieces', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010065D018172000': ('Moving Out 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006960121A8001': ('Piczle Lines DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006960121A8002': ('Piczle Lines DX 500 More Puzzles!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C5027060000': ('Magical Girl Witch Trials', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100701015846000': ('Unpacking', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100734016266000': ('MEGAMAN BATTLE NETWORK LEGACY COLLECTION Vol.2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007A800D520000': ('Refunct', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007AB012872000': ("NOBUNAGA'S AMBITION: Awakening (Asian version)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082D014B98000': ('Wife Quest', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008B1019442000': ('Piczle Lines 2: Into The Puzzleverse', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008B701BEE8000': ('Stacklands', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008E0019388000': ('Ultra Kaiju Monster Rancher', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009060193C4000': ("Five Nights at Freddy's: Security Breach", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009AD023F90000': ('PICROSS S CAPCOM CLASSICS edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A0C00E0DE000': ('Lonely Mountains: Downhill', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A1A00C5D8000': ('Picture Painting Puzzle 1000!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A2B013C4E000': ('Puppy Cross', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ADE018E72000': ('Logic Pic', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B1400E8FE000': ('Sakuna: Of Rice and Ruin', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B4101459A000': ('Hatsune Miku Logic Paint S', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B51020B68000': ('Terminator 2D: NO FATE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B6800B5C8000': ('Graveyard Keeper', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BD401D18A000': ('UNDER NIGHT IN-BIRTH II Sys:Celes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BD9004AB6000': ('Kingdom: New Lands', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1500B82E000': ('The World Ends with You -Final Remix-', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C2801F22C000': ('Tales of Berseria Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C4C00E73E000': ('Moving Out', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C8B0153CE000': ('Pictooi', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9100FAE2000': ('Depixtion', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CB000A142000': ('Phoenix Wright: Ace Attorney Trilogy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CCF012E9A000': ('ENDER LILIES: Quietus of the Knights', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD4012DCA000': ('ROMANCE OF THE THREE KINGDOMS XIV: Diplomacy and Strategy Expansion Pack Bundle (Asian version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D4A023450000': ('Football Manager 26 Touch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D5701E874000': ('Kubits Gallery', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D7B01AE58000': ('Picross S+', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC201AB0C000': ('NONO ADVENTURE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E000191B4000': ('Rune Factory 3 Special', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E1D01EB2E000': ('Squeakross: Home Squeak Home', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E2D00FE90000': ('TRIALS of MANA (Korean version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E63013E60000': ('ASTRONEER', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E7A019246000': ('Library Of Ruina', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EBF00E702000': ('STAR OCEAN First Departure R', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ECB0129BE000': ('SUPER ROBOT WARS 30 (Korean version)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010022201229A000': ('SUPER ROBOT WARS 30', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EE800C93E000': ('BLAZBLUE CENTRALFICTION Special Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F08018840000': ('PICROSS X : PICBITS VS UZBOROSS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F2200C984000': ('Mortal Kombat 11', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FD501F95A000': ('Viractal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FF500E738000': ('Nonograms Prophecy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010005501E68C000': ('Ace Attorney Investigations Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010014C011146000': ('Subnautica: Below Zero', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010016100A186000': ('SteamWorld Heist: Ultimate Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100199023B2E000': ('Atelier Ryza: Ever Darkness & the Secret Hideout DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001E9023920000': ('Trails in the Sky 1st Chapter (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010020400E1C2000': ('Raging Loop', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100210019428000': ('Prince of Persia: The Lost Crown', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100254027E50000': ('Village in the Shade', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010029200B6AA000': ('The Walking Dead: The Complete First Season', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010029B0118E8000': ('Need For Speed™ Hot Pursuit Remastered', 'target', '-', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'profile 60', '-'),
    '010029B018432000': ('Ghost Trick: Phantom Detective', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002B30028F6000': ('Celeste', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002CD00A51C000': ('Baba Is You', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100317013770000': ('Mario + Rabbids® Sparks of Hope', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010031F019294000': ('Super Monkey Ball Banana Rumble', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032E00E6E2000': ('Return of the Obra Dinn', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100346017304000': ('Taiko Risshiden V DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010036E00FB20000': ('The Great Ace Attorney Chronicles', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010038600B27E000': ('Bastion', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003B7023A12000': ('Atelier Ryza: Ever Darkness & the Secret Hideout DX (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003F00163CE000': ('Batman: Arkham City', 'limit', '-', 'own,60,40,30', 'own,60,40,30', 'own,60,40,30', '-', '-'),
    '010040801A4C8000': ('Blasphemous 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100429011144000': ('Subnautica', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010043B013C5C000': ('NEO: The World Ends with You', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010045C014650000': ('13 Sentinels: Aegis Rim (Japan)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004AB00A260000': ('DARK SOULS: REMASTERED', 'limit', 'steps', 'own,60', 'own,60', 'own,60', '-', '-'),
    '01004B10157F2000': ('Persona 5 Royal (Asia)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01004BD017080000': ('Suikoden I&II HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010051701FB46000': ('Monster Train 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010054B01AD92000': ('Unicorn Overlord (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010056B015FE8000': ('NieR:Automata The End of YoRHa Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01005E9023A14000': ('Atelier Ryza 2: Lost Legends & the Secret Fairy DX (Asia)', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100620012D6E000': ('Big Brain Academy: Brain vs. Brain', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010063301BD50000': ('SUPER ROBOT WARS Y', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100698009C6E000': ('Blasphemous', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006B1011B9E000': ("80's OVERDRIVE", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C5012DCE000': ('Romance of the Three Kingdoms XIV with Power Up Kit (KR)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C5015E84000': ('Disco Elysium - The Final Cut', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01006FE013472000': ('Mario Party Superstars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010075001CDAA000': ('Tools Up! Ultimate Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007BB017812000': ('Portal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089B00D09C000': ('AI: THE SOMNIUM FILES', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089C01E9CA000': ('SteamWorld Heist II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008C8012920000': ('Dying Light Platinum Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01008D7016438000': ('13 Sentinels: Aegis Rim (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010092B0091D0000': ('Team Sonic Racing', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009320084A4000': ('SteamWorld Dig', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100965017338000': ('Super Mario Party Jamboree', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A0902789A000': ('SpongeBob SquarePants: Titans of the Tide', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100A3900C3E2000': ('Paper Mario: The Origami King', 'limit', 'steps', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100A5C00D162000': ('Cuphead', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B9201406A000': ('Neon White', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009AA000FAA000': ('Sonic Mania', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010046701B488000': ('SHINOBI: Art of Vengeance', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006FD0080B2000': ('Overcooked! 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009B900401E000': ('Overcooked! Special Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100800015926000': ('Suika Game', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006BD001E06000': ('Minecraft: Nintendo Switch Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010071F0143EA000': ('Fire Emblem Warriors: Three Hopes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CB9018F5A000': ('Another Code: Recollection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100779004172000': ('Golf Story', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010057D0021E8000': ('Shovel Knight: Treasure Trove', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D900B984000': ('FEZ', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009FB016286000': ('Sonic Origins', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010086C00AF7C000': ('Yo-kai Watch 4++', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9801FEE6000': ('Yakuza Kiwami', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F7B002340000': ('FIFA 18', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007C6012CC8000': ('Minecraft Legends', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C2500FC20000': ('Splatoon 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010018300D006000': ('BOXBOY! + BOXGIRL!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C100EC08000': ('Minecraft Dungeons', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01002AF014F4C000': ("NINJA GAIDEN 3: Razor's Edge", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010044700DEB0001': ("Assassin's Creed: The Rebel Collection - Assassin's Creed Rogue", 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010044700DEB0000': ("Assassin's Creed: The Rebel Collection - Assassin's Creed IV: Black Flag", 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01006E001823C000': ('Sonic Racing CrossWorlds', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010018100CD46000': ('Resident Evil 5', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100309016E7A000': ('Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100A88012504000': ('art of rally', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B6F01DAF6000': ('Cardfight!! Vanguard Dear Days 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009B90006DC000': ('Super Mario Maker 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A83022A22000': ('Absolum', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AA400A238000': ('The Stretchers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ABD01785C000': ('Portal 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AE00096EA000': ('Hyrule Warriors: Definitive Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100B0500FE4E000': ('Good Job!', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100B1A00D8CE000': ('DOOM Eternal', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    '0100B7C00933A000': ('Pikmin 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BB8017F24000': ("Teenage Mutant Ninja Turtles: Shredder's Revenge", 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '0100BC300CB48000': ('FINAL FANTASY X/X-2 HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BD400DC52000': ('Spiritfarer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BF00112C0000': ('Catherine: Full Body', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C2A01A730000': ('ROMANCE OF THE THREE KINGDOMS 8 REMAKE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CA9002322000': ('SteamWorld Dig 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CE4010AAC000': ('FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CF401A98E000': ('Contra: Operation Galuga', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '0100D0E00E51E001': ('Hotline Miami', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0E00E51E002': ('Hotline Miami 2: Wrong Number', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D5B026844000': ('Silver Pines', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E44016C22000': ("Patrick's Parabox", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E65002BB8000': ('Stardew Valley', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E8B028B54000': ('Trails in the Sky 2nd Chapter (Asia)', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100EC9010258000': ('Streets of Rage 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ECB027316000': ('Japanese Rural Life Adventure', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '0100F3400332C000': ('Xenoblade Chronicles 2 (Japan)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100F5D01DA3A000': ('Brain Memory Training Academy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100307018934000': ('SIGNALIS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCD01525A000': ('Persona 3 Portable', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003B0012DC2000': ('Shin Megami Tensei III Nocturne HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E5E01C098000': ('Darkest Dungeon II', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    '0100092021C80000': ('Tomb Raider: Definitive Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100781020710000': ('NINJA GAIDEN: Ragebound', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E67012924000': ('The Witcher 3: Wild Hunt', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010009E0263CA000': ('Moomin: Midsummer Madness', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000B202041A000': ('Dreadout', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001B90277BE000': ('Woodo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010030B01DC52000': ('Constance', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010049901D704000': ('Shin chan: Shiro and the Coal Town', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010038E011940000': ('Puyo Puyo Tetris 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003EF007ABA000': ('Minecraft: Story Mode - Season Two', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100273018D70000': ('PAW Patrol World', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '010091B022A8A000': ('PAW Patrol Dino World', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '01009FB0172F4000': ('SpongeBob SquarePants: The Cosmic Shake', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '0100E46006708000': ('Terraria', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089A0197E4000': ('Vampire Survivors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009D60076F6000': ('Enter the Gungeon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B31015AF8000': ("Death's Door", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007DA0134C0000': ('Rogue Legacy 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010070201D1BA000': ('Core Keeper', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A21017C42000': ("Another Crab's Treasure", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010088501B8F2000': ('Cat Quest III', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008C50239BE000': ('Plants vs. Zombies: Replanted for Nintendo Switch™', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B87017D94000': ('SUPER BOMBERMAN R 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002D601ADBA000': ('RAIDOU Remastered: The Mystery of the Soulless Army', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001D301B83A000': ('Neva', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC300AC78000': ('The Messenger', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FCF002A58000': ('Ultimate Chicken Horse', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010010A00A95E000': ('Sayonara Wild Hearts', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100026016320000': ('River City Girls 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007B5017A12000': ('Sifu', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010063B012DC6000': ('SHIN MEGAMI TENSEI V', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01002FC00412C000': ('Little Nightmares', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010081B01777C000': ('THEATRHYTHM FINAL BAR LINE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010069301E220000': ('MARVEL vs. CAPCOM Fighting Collection: Arcade Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000B900D8B0000': ('Cadence of Hyrule: Crypt of the NecroDancer featuring The Legend of Zelda', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AA80194B0000': ('Pikmin 1', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100D680194B2000': ('Pikmin 2', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010045B018EC2000': ('WarioWare: Move It!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D9D00EE8C000': ('Atelier Ayesha: The Alchemist of Dusk DX', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01003AD01D316000': ('Planet of Lana', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004BA017CD6000': ('Biomutant', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B6400CA56000': ('DAEMON X MACHINA', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010032C00AC58000': ("Dragon's Dogma: Dark Arisen", 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100183010F12000': ('JUMP FORCE - Deluxe Edition', 'limit', '-', 'own,60,30,20', 'own,60,30,20', 'own,60,30,20', '-', '-'),
    '010019401051C000': ('Mario Strikers: Battle League', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A1A029580000': ('SONIC PICO PARK', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100111004460000': ('SONIC FORCES', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001270012B6000': ('SONIC FORCES', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100001019F6E000': ('Horizon Chase 2', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010029300E5C4000': ('The Stanley Parable: Ultra Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004FF021942000': ('EA SPORTS FC 26', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),   # 30 by default, 60 when picked
    '010054E01D878000': ('EA SPORTS FC 25', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),   # 30 by default, 60 when picked
    '0100696014F4A000': ('NINJA GAIDEN Σ2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010073C01AF34000': ('LEGO® Horizon Adventures™', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100F300169B6000': ('GRIME', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FA501AF90000': ('Castlevania Dominus Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100009013566000': ('There Is No Game: Wrong Dimension', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100016028148000': ('The Room 4: Old Sins', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010048B026AE8000': ('The Room Three', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100665017A3A000': ('The Room 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010001701248C000': ('Super Monkey Ball Banana Mania', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010008501186E000': ('Life is Strange: Before the Storm Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000A001E978000': ('MIO: Memories in Orbit', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01000AA018F24000': ('SANABI', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000D3015088000': ('Mini Motorways', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010016E004796000': ('Bridge Constructor Portal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010023201421E000': ('Atelier Firis: The Alchemist and the Mysterious Journey DX', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100D8701421C000': ('Atelier Sophie: The Alchemist of the Mysterious Book DX', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010095E018944000': ('Atelier Ryza 3: Alchemist of the End & the Secret Key', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01009A9012022000': ('Atelier Ryza 2: Lost Legends & the Secret Fairy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A4C023B34000': ('Atelier Ryza 3: Alchemist of the End & the Secret Key DX', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010022D016030000': ('Voice of Cards: The Beasts of Burden', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010071400F836000': ('Voice of Cards: The Isle Dragon Roars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C39012E2A000': ('Voice of Cards: The Forsaken Maiden', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001E0013208000': ('Capcom Arcade Stadium', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC60167B4000': ('Capcom Arcade 2nd Stadium', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002DD016E50000': ('CAPCOM FIGHTING COLLECTION', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010094E00B52E000': ("CAPCOM BEAT 'EM UP BUNDLE", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002CC003FE6000': ('Starlink: Battle for Atlas', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010031200E044000': ('Two Point Hospital', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D4A012FF2000': ('Two Point Campus', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100327005C94000': ('Kentucky Route Zero: TV Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100354017668000': ('A Little to the Left', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010035E0184E2000': ('Gloomhaven', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010036F01AE9E000': ('Pentiment', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003EC027CC8000': ('Deep Rock Galactic: Survivor', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010040502453E000': ('Vampire Crawlers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100453012FEA000': ('Green Hell', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004890117B2000': ('A Short Hike', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010051D00E3A4000': ('Rune Factory 4 Special', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010057D00B612000': ('Into The Breach', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010056500AD50000': ('Rogue Legacy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005B901F8EE000': ('LEGO® Voyagers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005D001AE48000': ('Double Dragon Gaiden: Rise of the Dragons', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010071800BA98000': ('Darksiders II Deathinitive Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01007740160D4000': ('DUSK', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010078C021280000': ('Monument Valley 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A0D02127E000': ('Monument Valley', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EC70226F0000': ('Monument Valley 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007FB013B10000': ('Alba', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010081D01E246000': ('Ticket To Ride', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008CD0172D6000': ('DREDGE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008E100E416000': ('PowerSlave Exhumed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BA5012E54000': ('Quake', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010091801BF70000': ('Roots of Pacha', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009F301D746000': ('The Rise of the Golden Idol', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A73016576000': ('Tinykin', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC800D022000': ('THE LAST REMNANT Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AD10185F8000': ('Nintendo World Championships: NES Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B62017E68000': ('Shovel Knight Dig', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BAB00E8C0000': ('LANGRISSERⅠ&Ⅱ', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1101EE5A000': ('High On Life', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100C5D01128E000': ('OlliOlli World', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D2600736A000': ('Fe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D3D02477A000': ('Suika Game Planet', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D8800B87C000': ('Cities: Skylines - Nintendo Switch Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC0012E48000': ('Wreckfest', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100DD30110CC000': ('Exit the Gungeon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E05011350000': ('Wingspan', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EF901E552000': ('ENDER MAGNOLIA: Bloom in the Mist', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F2900B3E2000': ('Killer Queen Black', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F7300B24E000': ('Sega Mega Drive Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F9600E746000': ('ESP Ra.De. Ψ', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100371013B3E000': ('Shadowrun Returns', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE1025DA8000': ('Opus Magnum: Complete Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C0401921A000': ('River City: Rival Showdown', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010026501B4C6000': ('Cricket 24', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01005CF01E784000': ('Teenage Mutant Ninja Turtles: Splintered Fate', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E1400BA96000': ('Darksiders Warmastered Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100FBD013AB6000': ('SnowRunner', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010002800B818000': ('Velocity 2X', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000500296CA000': ('Cubic Cosmos', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000BA01D500000': ("Touhou Mystia's Izakaya", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000C0029156000': ('Dicevaders', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010012B020FDA000': ('the Game Of Life for Nintendo Switch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010012F017576000': ('Game Boy Advance – Nintendo Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010016101100A000': ('The House in Fata Morgana - Dreams of the Revenants Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100204021538000': ('King of Tokyo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010025801CEA8000': ('stitch.', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002620102C6000': ('BioShock 2 Remastered', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01002AA026586000': ('Maid of Salvation', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010031101D400000': ('Shantae Advance: Risky Revolution', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010033500E0DC000': ('Curious Expedition 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003620068EA000': ('Hand of Fate 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010036D01937E000': ('Jack Jeanne', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003A8019D74000': ('R-Type Tactics I • II Cosmos', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003B4015BE4000': ('The Sokoban', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010042B015582000': ('Spelunker HD Deluxe', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010049C0075F0000': ('OPUS: The Day We Found Earth', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010051D010FC2000': ('Yo-kai Gakuen Y: Waiwai Gakuen Seikatsu', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100522014E10000': ('Islanders', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100522020894000': ('ISLANDERS: New Shores', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100538012496000': ('Grindstone', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010068B0185E8000': ('Richman 4 Fun', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010069C00401A000': ('RIVE: Ultimate Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006BE029808000': ('ZENONIA 1', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006F40119B6000': ('Cultist Simulator: Initiate Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100748009A28000': ('Manual Samuel', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010079500E0DA000': ('Curious Expedition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007CB025C58000': ('Volcano Princess', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010081A00EE62000': ('Boomerang Fu', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082301EC24000': ('Touhou Danmaku Kagura Phantasia Lost', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008E700CAAC000': ('Istanbul: Digital Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009040091E0000': ('Wolfenstein II: The New Colossus', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A3E015E2C000': ('MIYAMOTO', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A77018EA0000': ('Dragon Quest Monsters: The Dark Prince', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A9101418C000': ('BUSTAFELLOWS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A9B0187CA000': ('ANONYMOUS;CODE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AAA00ACBE000': ('Risk of Rain', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AD10102B2000': ('BioShock Remastered', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100BC402704C000': ('Eternal Palace Sakura', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE7013E06000': ('Ni no Kuni II: Revenant Kingdom', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C62011050000': ('Game Boy – Nintendo Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D2C024D06000': ('Love Is All Around 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E910103B4000': ('Thronebreaker: The Witcher Tales', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EA300DE6E000': ('Réussir : Code de la route', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EF802631A000': ("Bluey's Quest For The Gold Pen", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F57028F40000': ('StarVaders', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F6F0207CC000': ('BUSTAFELLOWS season2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FD101186C000': ('Life is Strange 2', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01001BE01908C000': ('HOT WHEELS UNLEASHED 2 - Turbocharged', 'limit', '-', 'own,60,45,40,30', 'own,60,45,40,30', 'own,60,45,40,30', '-', '-'),
    '010026800E304000': ('SUPER ROBOT WARS X', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010029A0250DE000': ('Dark Auction', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01002C000B552000': ("Taiko no Tatsujin: Drum 'n' Fun!", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100316025376000': ('Dome Keeper', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100367012A7E000': ('Iron Meat', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100394011C30000': ('Scott Pilgrim vs. The World: The Game', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010068201A48C000': ('The Mortuary Assistant', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100783020A1A000': ('Kynseed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008E200C5C2000': ('Muse Dash', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A00026D70000': ('Godzilla: Destroy All Monsters Melee Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A23026CF6000': ('Slots & Daggers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A650179CA000': ('Citizen Sleeper', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A9501759E000': ('Emio – The Smiling Man: Famicom Detective Club', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ABA02501A000': ('CloverPit', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B4001F81C000': ('Citizen Sleeper 2: Starward Vector', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B41013C82000': ("Cruis'n Blast", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D90020486000': ('Dog Man: Mission Impawsible', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E1700C31C000': ('GRIS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001040220E8000': ('Troublemaker', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100E390124D8000': ('Ys IX: Monstrum Nox', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005EB0269DE000': ('My Little Puppy', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01004240237F6000': ('Biped 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010067E01198A000': ('Biped', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC300919A000': ('Firewatch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003DE00C95E000': ('Mary Skelter 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010008E01E32A000': ('S.T.A.L.K.E.R.: Call of Prypiat', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D9702286C000': ('BEYBLADE X EVOBATTLE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BCA0135A0000': ('Taiko no Tatsujin: Rhythm Festival', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCA00DA7E000': ('Contra Anniversary Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BCE010E1A000': ('NAMCO MUSEUM ARCHIVES Vol 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010084E010E18000': ('NAMCO MUSEUM ARCHIVES Vol 1', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000CE002072000': ('The LEGO® NINJAGO® Movie Video Game', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A760232D2000': ('LEGO Party', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009440095FE000': ('Pode', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010039501405E000': ('Blanc', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E09009600000': ('ibb & obb', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B3600AE9A000': ('FINAL FANTASY X/X-2 HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EE40143B6000': ('Fire Emblem Warriors: Three Hopes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100854015868000': ('Star Wars: Knights of the Old Republic', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006B7014156000': ('FINAL FANTASY II (Pixel Remaster)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AA50140CA000': ('Danganronpa S: Ultimate Summer Camp (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001AB0140F2000': ('Danganronpa V3: Killing Harmony Anniversary Edition (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000D20140F0000': ('Danganronpa 2: Goodbye Despair Anniversary Edition (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BF70140EE000': ('Danganronpa: Trigger Happy Havoc Anniversary Edition (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F3B010F56000': ('Rogue Robots', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100687019644000': ('Grammarian LTD', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010040D00BCF4000': ('Storm Boy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006E1004404000': ('Ben 10', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100ED9024EB8000': ('Outbound', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100DBC012C9E000': ('Beyond Blue', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01006DC020DB8000': ('Patapon 1+2 Replay', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100E2600DBAA000': ('Haven', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010070D009FEC000': ('LEGO DC Super-Villains', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010025C0145D4000': ('GUNDAM BREAKER 4', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010019C00E9CC000': ('The Witcher 3: Wild Hunt — Complete Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01003DA010E8A000': ('Miitopia', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010040601FFDE000': ('MySims', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032B015D66000': ('The DioField Chronicle', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01009510001CA000': ('FAST RMX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E2E0152E4000': ('DRAGON QUEST X Rise of the Five Tribes Offline', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F19006E04000': ('LEGO The Incredibles', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01001DD020796000': ('The Expanse: A Telltale Series - Deluxe Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010096F00FF22000': ('Borderlands 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E12013C1A000': ('Tactics Ogre: Reborn', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0B01C4F4002': ('METAL GEAR SOLID 4: Guns of the Patriots', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100FA10190A0000': ('NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (Japanese release)', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100D010190A8000': ('NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (Asian release)', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010083A016192000': ('Danganronpa V3: Killing Harmony Anniversary Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E0D01F224000': ('Tales of Berseria Remastered (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010077B00E046000': ('Spyro Reignited Trilogy', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01004AD014BF0000': ('Sonic Frontiers', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010007B010FCC000': ('Sniper Elite 4', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100F6C00641C000': ('A.O.T. 2: Final Battle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EB60159E4000': ('Aeterna Noctis', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01008EE0177A8000': ('Doraemon Story of Seasons - Friends of the Great Kingdom', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100DFD026430000': ('inKONBINI: One Store, Many Stories', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010039000B68E000': ("MY HERO ONE'S JUSTICE", 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '01009B500007C000': ('ARMS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100317014B7C000': ('Bomb Rush Cyberfunk', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009EA00B714000': ('Horizon Chase Turbo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010031B0145B4000': ('Road 96', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082E012A84000': ('STORY OF SEASONS: Pioneers of Olive Town', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006FE005B6E000': ('Sky Force Reloaded', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B3C014BDA000': ('SEGA Genesis – Nintendo Switch Online', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008AF01AD22000': ('The Patrick Star Game', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007680281C2000': ('Touhou Koumakyou: New Classic - the Embodiment of Scarlet Devil', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010083802449A000': ('#DRIVE Rally', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005B100C268000': ('APE OUT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010090F00A76A000': ('BlazBlue: Cross Tag Battle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010054500F564000': ('Bookbound Brigade', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D1001512000': ('Cars 3: Driven to Win', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001C500E72E000': ('Dragon Quest Builders 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EA001813A000': ('Dungeon Village 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000A001171A000': ('FIFA 21 Legacy Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002E2014158000': ('FINAL FANTASY III (Pixel Remaster)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004B301415A000': ('FINAL FANTASY IV (Pixel Remaster)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC101BFA2000': ('Fit Boxing 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006DD00CC96000': ('GIRLS und PANZER Dream Tank Match DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BB801B79C000': ('Hauntii', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010059C002AC2000': ('Minecraft: Story Mode - The Complete Adventure', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D0016AF4000': ('Neptunia x SENRAN KAGURA: Ninja Wars', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005E100A4F0000': ('Phoenotopia: Awakening', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000AF015596000': ('Pocky & Rocky Reshrined', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003CE018AF6000': ('SAMURAI MAIDEN', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002BE016054000': ('SD GUNDAM BATTLE ALLIANCE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D4D00AC62000': ('SEGA AGES OUTRUN', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005F80166FA000': ('Senren * Banka', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004F4014C62000': ('Stranded Deep', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FB701C48C000': ('Tale of Immortal', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001C70249B8000': ('The Invincible', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010040C01D248000': ('The Legend of Heroes: Trails through Daybreak', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010012A017F18000': ('WITCH ON THE HOLY NIGHT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100842014E72000': ('Webbed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005E8013CD8000': ('Cotton Reboot!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009120119B4000': ('Deathsmiles I・II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010053E002EA2000': ('Fate/EXTELLA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A4301AA0C000': ('METAL GEAR SOLID 2: Sons of Liberty - Master Collection Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010002F001220000': ('NAMCO MUSEUM', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BAB01113A000': ('Neon Abyss', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010052002641E000': ('Neon Abyss 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010050001F7E4000': ('コットンリブート ハイテンション！', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010099F013898000': ('World War Z', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010080B00AD66000': ('Undertale', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010029600D56A000': ('Katana ZERO', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009C8009026000': ('LIMBO', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DEC01622A000': ('Chicory: A Colorful Tale', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010093D00C726000': ('Downwell', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003B200B372000': ('Hyper Light Drifter - Special Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D1801A0F4000': ('Risk of Rain Returns', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B05026436000': ('TetherGeist', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010013401ABDC000': ('The Cosmic Wheel Sisterhood', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D1C01B5B6000': ('The Case of the Golden Idol', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FB700D224000': ("Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy – Deluxe Edition", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FDB00AA80000': ("Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy DX+", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008B101B87A000': ('FM24 Touch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008EF00C900000': ('The Journey Down Trilogy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003F800CF5C000': ('NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008F1008DA6000': ('Darkest Dungeon', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010014E00DB56000': ('Digimon Story Cyber Sleuth: Complete Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100217023F6C000': ('Well Dweller', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD801CE5E000': ('Balatro', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010040A01407E000': ('The Smurfs Mission Vileaf', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B3202490A000': ('Windswept', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100584014660000': ('Mecha Ritz: Steel Rondo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000EF0185BE000': ('Sophstar', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000750246F0000': ('Shrek 2 Remastered', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '0100D4A00B284000': ('ARK: Survival Evolved - Ultimate Survivor Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC800A602000': ('GRID Autosport', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC701A388000': ('THE KING OF FIGHTERS XIII GLOBAL MATCH', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FDE0228C6000': ('Taxi Chaos 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010047E01EA24000': ('Star Overdrive', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001E30126A0000': ('MELTY BLOOD: TYPE LUMINA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F15003E64000': ('Fire Emblem Warriors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CA400E300000': ('SUPER ROBOT WARS V', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C900CC60000': ('SUPER ROBOT WARS T', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100170008728000': ("ACA NEOGEO THE KING OF FIGHTERS '97", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010086300486E000': ('ACA NEOGEO METAL SLUG 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC20128AC000': ('CHRONO CROSS: THE RADICAL DREAMERS EDITION', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC20128AC001': ('CHRONO CROSS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC20128AC002': ('RADICAL DREAMERS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C07018CA6000': ('Baten Kaitos I & II HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C07018CA6001': ('Baten Kaitos I', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C07018CA6002': ('Baten Kaitos II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100670014482000': ('Assassin’s Creed® The Ezio Collection', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100670014482001': ('Assassin’s Creed Brotherhood', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100670014482002': ('Assassin’s Creed Revelations', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100670014482003': ('Assassin’s Creed Revelations — The Lost Archive', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01006C70146A2000': ('Child of Light Ultimate Edition + Valiant Hearts: The Great War', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C70146A2001': ('Child of Light Ultimate Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C70146A2002': ('Valiant Hearts: The Great War', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009120119B4001': ('Deathsmiles I', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009120119B4002': ('Deathsmiles II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0B00FB74000': ('XCOM 2 Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0B00FB74001': ('XCOM 2 Collection: XCOM 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0B00FB74002': ('XCOM 2 Collection: War of the Chosen', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DBD024EF6002': ('BLUE REFLECTION Quartet: Second Light', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100DBD024EF6005': ('BLUE REFLECTION Quartet: BLUE REFLECTION', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A1C00359C000': ('TowerFall', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100BBD00D9D6000': ('The Pyraplex', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003DD00D658000': ('Bulletstorm: Duke of Switch Edition', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100DBA0193F6000': ('Milk inside a bag of milk and Milk outside a bag of milk', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006C600E46E000': ('Samurai Jack: Battle Through Time', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100366013DA8000': ('Gas Guzzlers Extreme', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100956016464000': ('Kao the Kangaroo', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '010037C022390000': ('Hitman: Absolution', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005E902232A000': ('Mortal Kombat: Legacy Kollection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F4001E3A0000': ('Ys Memoire: The Oath in Felghana', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DA201EBF8000': ('Disney Epic Mickey: Rebrushed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EAE003A5A000': ('Fire Emblem Warriors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003B90136DA000': ("Shadowverse: Champion's Battle", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E0600BBC8002': ('GRANDIA II HD Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D501A326000': ('Disgaea 7: Vows of the Virtueless', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D8400F816000': ('Disgaea 4 Complete+ (KR)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D7F00FAAA000': ('The Great Ace Attorney Chronicles (CN)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1301A9C2000': ('METAL GEAR SOLID - Master Collection Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B8E026374000': ("DEMONS' NIGHT FEVER", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A3E010E56000': ('A-Train: All Aboard! Tourism', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100926016012000': ('PowerWash Simulator', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001BE027AC2000': ('Flight Simulator 2026', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010093C01F256000': ('MOBILE SUIT GUNDAM SEED BATTLE DESTINY REMASTERED', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010067B017588000': ('Endless Ocean Luminous', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001950137D8000': ('The Hong Kong Massacre', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006BD018B54000': ('The Plucky Squire', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100EBE002B3E000': ('ACA NEOGEO METAL SLUG', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BA8001DC6000': ('ACA NEOGEO METAL SLUG 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009CE00AFAE000': ('ACA NEOGEO METAL SLUG 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004C000AFDC000': ('ACA NEOGEO METAL SLUG 5', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EB2001DCC000': ("ACA NEOGEO THE KING OF FIGHTERS '94", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009DC001DB6000': ("ACA NEOGEO THE KING OF FIGHTERS '95", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006F0004FB4000': ("ACA NEOGEO THE KING OF FIGHTERS '96", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B42001DB4000': ("ACA NEOGEO THE KING OF FIGHTERS '98", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010048200AFC2000': ('ACA NEOGEO THE KING OF FIGHTERS 2001', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CFD00AFDE000': ('ACA NEOGEO THE KING OF FIGHTERS 2002', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EF100AFE6000': ('ACA NEOGEO THE KING OF FIGHTERS 2003', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100583001DCA000': ("ACA NEOGEO THE KING OF FIGHTERS '99", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B97002B44000': ('ACA NEOGEO THE KING OF FIGHTERS 2000', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008FD004DB6000': ('ACA NEOGEO METAL SLUG X', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EE601A408000': ('Arcade Archives TETRIS THE ABSOLUTE THE GRAND MASTER 2 PLUS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010099801870E000': ('Atari 50: The Anniversary Celebration', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B7D0022EE000': ('Cave Story+', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FAA020246000': ('Tetris® Forever', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A9800E9B4000': ('Disgaea 4 Complete+', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010078D000F88000': ('DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B28014132000': ('Samurai Warriors 5', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000BF0152FA000': ('Zombie Army 4: Dead War', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010017A0128C4000': ("JoJo's Bizarre Adventure: All-Star Battle R", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D2F00D5C0000': ('Nintendo Switch Sports', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E66010ADE000': ('Crysis Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100582010AE0000': ('Crysis 2 Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD3010AE2000': ('Crysis 3 Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006BB00800A000': ('NARUTO SHIPPUDEN™: Ultimate Ninja® STORM 3 Full Burst', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EC800800C000': ('NARUTO SHIPPUDEN: Ultimate Ninja STORM TRILOGY', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FE701475A000': ("Teenage Mutant Ninja Turtles: Shredder's Revenge", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C9F009F7A000': ('Xenoblade Chronicles 2: Torna - The Golden Country', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000A10041EA000': ('The Elder Scrolls V: Skyrim', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001A5014220000': ('Atelier Lydie & Suelle: The Alchemists and the Mysterious Paintings DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F67016E1E000': ('COTTON Fantasy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010020901D47E000': ('LUNARiA -Virtualized Moonchild-', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010003402954C000': ('GRIME II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010066C027434000': ('Super Woden Rally Edge', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008EC006BE2000': ('Art of Balance', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009CD00E3AA000': ('Ben 10: Power Trip', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01007690040A0000': ('LEGO MARVEL Super Heroes 2', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100D830204E0000': ('Tape to Tape', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FC60185AE000': ('Mario + Rabbids® Sparks of Hope', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0400D27A000': ('Romancing SaGa 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F0E0136BE000': ('Uncharted Waters IV with Power-Up Kit HD Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005C600AC68000': ('Valkyria Chronicles 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1300BBC6000': ('ABZU', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100361007268000': ('MotoGP™18', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100626011656000': ('The Outer Worlds', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '0100E5600EE8E000': ('Atelier Escha & Logy: Alchemists of the Dusk Sky DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007E700DBF6000': ("MY HERO ONE'S JUSTICE 2", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001340271EC000': ('Hello Kitty Party Land', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F3E024DFC000': ('Another Eden Begins', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000F9020CD4000': ('Atelier Resleriana: The Red Alchemist & the White Guardian', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010053B0117F8000': ('Biped', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005A901EE3E000': ('Hyperdimension Neptunia Unlimited', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003BC0000A0000': ('Splatoon 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F8F0000A2000': ('Splatoon 2 (Europe)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100839022642000': ('Harvest Moon: Echoes of Teradea', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010062200D392000': ("Dr Kawashima's Brain Training for Nintendo Switch (Korea)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004B800D0E8000': ('MotoGP 19', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001FA00FBBC000': ('MotoGP 20', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010040401D564000': ('MotoGP 24', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100216014472000': ('FIFA 22 Legacy Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009D600CA88000': ('Shin Sangoku Musou 7 with Moushouden DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C8B00C4AE000': ('SpeedRunners', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004CC023582000': ('SpeedRunners 2: King of Speed', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01004C80299B6000': ('Look Outside', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E6701DF4E000': ('Ravenswatch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100990011866000': ('Aokana - Four Rhythms Across the Blue', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009F701688E000': ('Lorelei and the Laser Eyes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010079400BEE0000': ('The Room', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EDB01D368000': ('Valiant Hearts: Coming Home', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008310154C4000': ("Shadowrun: Dragonfall - Director's Cut", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C610154CA000': ('Shadowrun: Hong Kong - Extended Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100918018510000': ('NEEDY STREAMER OVERLOAD', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010076D00E4BA000': ('Risk of Rain 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C0E00F0AC000': ('Double Dragon & Kunio-kun: Retro Brawler Bundle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E2F014F46000': ('NINJA GAIDEN Σ', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC601B96E000': ("Dungeons of Dreadrock - The Dead King's Secret", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100812014172000': ('Danganronpa: Trigger Happy Havoc Anniversary Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010083A014174000': ('Danganronpa 2: Goodbye Despair Anniversary Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010063F014176000': ('Danganronpa V3: Killing Harmony Anniversary Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DF3014170000': ('Danganronpa S: Ultimate Summer Camp', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010065A014024000': ('Grand Theft Auto: San Andreas – The Definitive Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100C3C012718000': ('Grand Theft Auto III – The Definitive Edition', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100CC00102B4000': ('Tony Hawk’s™ Pro Skater™ 1 + 2', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01000AD01F94A000': ("Tony Hawk's™ Pro Skater™ 3 + 4", 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010029F01BA3E000': ('Xuan Yuan Sword 7', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010055700CEA8000': ('SD GUNDAM G GENERATION CROSS RAYS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B620139D8000': ('The Game Of Life 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010011600C946000': ('Travis Strikes Again: No More Heroes', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006B0016AD6000': ('Taiko no Tatsujin: Rhythm Festival', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E98006F22000': ('Bad North', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100052004384000': ('Axiom Verge', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CBB027BA4000': ('Avatar Legends™: The Fighting Game', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010036B0034E4000': ('Super Mario Party', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007F600B134000': ("Assassin's Creed® Ⅲ Remastered", 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01003A30012C0000': ('LEGO® CITY UNDERCOVER', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100643002136000': ('Resident Evil Revelations', 'target', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'profile 60', '-'),
    '0100EAB0183F4000': ('Harvest Moon - The Winds of Anthos', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000D500D08A000': ('Brothers: A Tale of Two Sons', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010054400D2E6000': ('SEGA AGES Virtua Racing', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E000276F6000': ('The Wolf Among Us Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010040701B948000': ('STAR WARS™: Battlefront Classic Collection', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01001CC00FA1A000': ('Hatsune Miku: Project DIVA Mega Mix', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006CB010840000': ('Oceanhorn 2: Knights of the Lost Realm', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01006A300BA2C000': ('Umineko When They Cry Saku: Symphony of Catbox and Dreams', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B2301F4A8000': ('Life is Strange: Double Exposure', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100751018DBA000': ('WITCH ON THE HOLY NIGHT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100011005D92000': ('Batman - The Telltale Series', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100E6300AA3A000': ('Batman: The Enemy Within', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010060F00AA70000': ('The Walking Dead: The Final Season', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007FC00206E000': ('The LEGO® NINJAGO® Movie Video Game', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01009F20086A0000': ('Ikaruga', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006E5019C5A000': ('PARANORMASIGHT: The Seven Mysteries of Honjo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FA801DB0A000': ("PARANORMASIGHT: The Mermaid's Curse", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C1E01666E000': ('RichMan 10', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ACB0187C0000': ('RichMan11', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E3401D660000': ('ACE COMBAT™7: SKIES UNKNOWN DELUXE EDITION', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010039301B7E0000': ('ACE COMBAT™7: SKIES UNKNOWN DELUXE EDITION', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100F8F014190000': ('Darksiders III', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01003D90058FC000': ('CrossCode', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B3F000BE2000': ('POKKÉN TOURNAMENT DX', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006F7001D10000': ('Monster Boy and the Cursed Kingdom', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E5600D446000': ('Ni no Kuni: Wrath of the White Witch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100921006A04000': ('Night in the Woods', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F7901971C000': ('Dungeons 4 - Nintendo Switch™ Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C56010FD8000': ('Plants vs. Zombies: Battle for Neighborville', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010052A01E9C0000': ('ASTLIBRA Revision GAIDEN', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100543019CB0000': ('Chants Of Sennaar', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006F900BF8E000': ('Everybody 1-2-Switch!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E1C0252F8000': ('Maestro', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004D8020468000': ('I am an Air Traffic Controller AIRPORT HERO Centrair 20TH ANNIVERSARY', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE6017C7A000': ('Akai Katana Shin', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010036C01F8D8000': ('Angel at Dusk', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008A301952C000': ('Cosmo Dreamer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D11013E6A000': ('ESCHATOS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D700189C0000': ('Graze Counter GM', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000CA019236000': ('Hazelnut Hex', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003CA01952E000': ('Like Dreamer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EC100A790000': ('PSYVARIAR DELTA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D1E01FB56000': ('Pipistrello and the Cursed Yoyo', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100710013ABA000': ('Spelunky', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC602974E000': ("TANUKI: Pon's Summer", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005010150CA000': ('Vagante', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007CD01FAE0000': ('BAKERU', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010033500B7B6000': ('Darkwood', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FA401961E000': ('Disney Illusion Island', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100751007ADA000': ("Don't Starve", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010096801809A000': ('Ghost Song', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010065001E400000': ('Killing Time: Resurrected', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE6015772000': ('Metal Slug Tactics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010014E017B14000': ('OMORI', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D4F01ABF2000': ('Princess Maker 2 Regeneration (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FBD00F5F6000': ('Remothered: Broken Porcelain', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100153014544000': ('STAR WARS: The Force Unleashed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082F015576000': ('FATAL FRAME: Maiden of Black Water', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B3701E718000': ('Romancing SaGa 2: Revenge of the Seven', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B1300FF08000': ('The Wonderful 101: Remastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C11009378000': ('Valkyria Chronicles 4', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010003000E146000': ('Mario & Sonic at the Olympic Games Tokyo 2020', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC802164A000': ('Big Buck Hunter: Ultimate Trophy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ED000D390000': ('Dr Kawashima’s Brain Training for Nintendo Switch', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010069301B1D4000': ('Monster Hunter Stories', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010093E01CEFE000': ('GUNDAM BREAKER 4', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '01005BF00E4DE000': ('Rabi-Ribi', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD901E498000': ('System Shock 2: 25th Anniversary Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01008D10115C2000': ('Hermitage: Strange Case Files', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BBF0122B4000': ('Sally Face', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A3F00C536000': ('Kill la Kill The Game - IF', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B5D0238B4000': ('Rue Valley', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D440196AC000': ('Rune Factory 3 Special', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100449011506000': ('The Last Campfire', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010003B027152000': ('Whisper of the House', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010008000C8F6000': ('Lyrica', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A9C0134DE000': ('Lyrica2 Stars align', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001BA027DD8000': ('Honogurashi no Niwa (Village in the Shade, Japan)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01009DE014D6E000': ('Metallic Child', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B2401D2A8000': ('Urban Myth Dissolution Center', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BF2019B98000': ('Kizuna AI - Touch the Beat!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100EB500D92E000': ('GROOVE COASTER WAI WAI PARTY!!!!', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006D4003BCE000': ('Guns Gore and Cannoli 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010008A021BF4000': ('CONERU -DIMENSION GIRL-', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010009C01DDDA000': ('Yasha Legends of the Demon Blade', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010010701FB5E000': ('Kemono Teatime', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001AD01ABE8000': ('CRYMACHINA', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032C01C4C0000': ('Natsuno-Kanata: Beyond Summer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003A10208FA000': ('Noctuary', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003DA0254A4000': ('BlazBlue Entropy Effect X', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010076202629E000': ('Dragon Loop', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100820013612000': ('Shady Part of Me', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B4D023D4C000': ('Death end re;Quest Code Z', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D11022B68000': ('GIRLS MADE PUDDING', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D29019BE4000': ('Sixtar Gate: STARTRAIL', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E62024012000': ('Zumba - Galactic Marble Blast', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E7B016778000': ('CRYSTAR', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F5801190A000': ('Puyo Puyo Tetris 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C2801CFB8000': ('PAC-MAN WORLD 2 Re-PAC', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ACF013E9A000': ('Skul: The Hero Slayer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002EE01BAE0000': ('I am an Airtraffic Controller AIRPORT HERO HANEDA ALLSTARS', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CD301354E000': ('Sam & Max Save the World', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01005A700ECF8000': ('Sunless Sea: Zubmariner Edition', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100500012AB4000': ('Life is Strange: True Colors', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A4B012D72000': ('Roguebook', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010091201A3F2000': ('BZZZT', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B1600E9AE000': ('CARRION', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010004401BFDE000': ('Anomaly Agent', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DF200B24C000': ('Assault Android Cactus+', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100496004194000': ('The Mummy Demastered', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010082501B6E4000': ('Star Wars: Dark Forces Remaster', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B4001E0E6000': ('Shadow Labyrinth', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C6000EEA8000': ('Warhammer 40,000: Mechanicus', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000A101E9DA000': ('Peglin', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010048F0195E8000': ('Quake II', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CDC00D8D6000': ('Turok 2: Seeds of Evil', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010085500D5F6000': ('Turok', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C3A017834000': ('Prodeus', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DA30189CA000': ('NeverAwake', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100434022E6A000': ('Mouthwashing', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D1A01D7BA000': ('Turbo Overkill', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001C100E772000': ('LEGO® Jurassic World™', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003BD00CAAE000': ('Wolfenstein: Youngblood', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000BD00CE64000': ('Vampyr', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '0100A4301AA0C001': ('METAL GEAR SOLID 2: Sons of Liberty', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ED9018F3E000': ('Eiyuden Chronicle: Hundred Heroes', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01006E0022D04000': ('Ys Memoire: Revelations in Celceta', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010009800203E000': ('WWE 2K18', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010089C00DA6A000': ('ONE PIECE: Pirate Warriors 4 (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100478018A0E000': ('SWORD ART ONLINE Fractured Daydream', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010022400BE5A000': ('Yu-Gi-Oh! Legacy of the Duelist : Link Evolution', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BDC00A664000': ('KAMEN RIDER CLIMAX SCRAMBLE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100277011F1A000': ('Super Mario Bros. 35', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000AE025452000': ('Winning Post 10 2026', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010059100D928000': ('Heaven Dust', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCD01E9EE000': ('LUNAR Remastered Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCD01E9EE001': ('LUNAR: Silver Star Story Complete (Remastered Collection)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DCD01E9EE002': ('LUNAR 2: Eternal Blue Complete (Remastered Collection)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100855015500000': ('Sam & Max: Beyond Time and Space', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '01001920156C2000': ('The Legend of Heroes: Trails from Zero', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FBE015910000': ('The Legend of Heroes: Trails to Azure', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C6F01C4F8000': ('METAL GEAR SOLID: Peace Walker - Master Collection Version (Japan)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C6F01C4F8001': ('METAL GEAR SOLID: Peace Walker (Japan)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010099801C4FA000': ('METAL GEAR SOLID: Peace Walker - Master Collection Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010099801C4FA001': ('METAL GEAR SOLID: Peace Walker', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010071B00F63A000': ('Eastward', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100554023408000': ('Pokémon FireRed Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010034D02340E000': ('Pokémon LeafGreen Version', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D870045B6000': ('Nintendo Entertainment System – Nintendo Classics', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DD300CF3A000': ('Timespinner', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CEA007D08000': ('Crypt of the NecroDancer', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D0B01C4F4003': ('METAL GEAR SOLID 4: Guns of the Patriots (MGS1 flashback)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010021101831E000': ('Return to Monkey Island', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000B20117B8000': ('Re:ZERO -Starting Life in Another World- The Prophecy of the Throne', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100C18014DC0000': ('Unavowed', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010092A00D43C000': ('The Talos Principle', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010019C023004000': ('Until Then', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010019D01D736000': ('ROMANCE OF THE THREE KINGDOMS 8 REMAKE (Asia)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007BA01B9B2000': ('Pummel Party', 'limit', '-', 'own,60,45,40,30', 'own,90,60,45,40,30', 'own,120,90,60,45,40,30', '-', 'high'),
    '0100B250133B0000': ("NINJA GAIDEN 3: Razor's Edge", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007200201C8000': ('Stella of The End', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100273013ECA000': ('Summer Pockets REFLECTION BLUE', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ADA012370000': ("Shantae: Risky's Revenge - Director's Cut", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE500BEA2000': ('Transistor', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FC10159EC000': ('Space Marshals 3', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006CF00CF60000': ('NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (European release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010084D00CF5E000': ('NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (American release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010020100CF62000': ('NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B880154FC000': ('Persona 5 Royal (Japanese release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100C11012C68000': ('Sniper Elite 4 (Asian release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010055B01AA08000': ('CRYMACHINA (NIS America release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007D000AD8A000': ('Child of Light Ultimate Edition (standalone)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100744001588000': ('Cars 3: Driven to Win (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01001080208AA000': ('Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles 2 (Korean release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '010009D018A06000': ('SWORD ART ONLINE Fractured Daydream (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010065A01CFB6000': ('PAC-MAN WORLD 2 Re-PAC (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100008011882000': ('Sakuna: Of Rice and Ruin (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B1500EF32000': ('Sakuna: Of Rice and Ruin (European release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100D82012300000': ('Sakuna: Of Rice and Ruin (Korean release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000DA017CF0000': ('Fate/Samurai Remnant (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100B0701AA78000': ('Fate/Samurai Remnant (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000DF01234A000': ('Remothered: Broken Porcelain (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000E10133B2000': ('Remothered: Broken Porcelain (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000E10094D0000': ('Crypt of the NecroDancer (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01000F5014620000': ('Danganronpa V3: Killing Harmony Anniversary Edition (Chinese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010010401BC1A000': ('Double Dragon Gaiden: Rise of the Dragons (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010022A02008C000': ('Rune Factory: Guardians of Azuma (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CFB01CDCE000': ('Rune Factory: Guardians of Azuma (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100285016010000': ('Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles (Japanese release)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01004B2016E7C000': ('Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles (Korean release)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010028D005A3C000': ('The Elder Scrolls V: Skyrim (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DC400CC5C000': ('SUPER ROBOT WARS T (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01002C300CC5E000': ('SUPER ROBOT WARS T Premium Anime Song & Sound Edition (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010032F00C04A000': ('Diablo III: Eternal Collection (Japanese release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '01003310159F8000': ('SnowRunner (Japanese release)', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010033900F308000': ('Graveyard Keeper (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01003C700009C000': ('Splatoon 2 (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01004E301138E000': ('Piczle Cross Adventure (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006E60131B6000': ('Immortals Fenyx Rising (Asian release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01006EB012FEC000': ('Phoenotopia: Awakening (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100748021808000': ('The Hundred Line -Last Defense Academy- (another edition)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010079C01CFA6000': ('The Hundred Line -Last Defense Academy- (Japanese release)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '0100D9D021782000': ('The Hundred Line -Last Defense Academy- (Asian release)', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '010077C01769C000': ('Kao the Kangaroo (Japanese release)', 'target', '-', 'own', 'own', 'own', 'profile 30', '-'),
    '01008120128C2000': ("JoJo's Bizarre Adventure: All-Star Battle R (Japanese release)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010098A0128C6000': ("JoJo's Bizarre Adventure: All-Star Battle R (Asian release)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100908017CC8000': ('Wreckfest (Japanese release)', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '010099700B01A000': ('Valiant Hearts: The Great War (standalone)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A3A00E302000': ('SUPER ROBOT WARS V Premium Anime Song & Sound Edition (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100A7A01538C000': ('Alba (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100ABA011FC0000': ('Biped (Chinese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100AC0012068000': ('Streets of Rage 4 (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BE300FF62000': ("Hatsune Miku: Project DIVA MEGA39's (Korean release)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F3100DA46000': ("Hatsune Miku: Project DIVA MEGA39's (Japanese and Asian release)", 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100CB8005B26000': ('DAEMON X MACHINA (Japanese and Asian release)', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100D1F00EB72000': ('Wolfenstein: Youngblood (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100DF301FA3C000': ('Life is Strange: Double Exposure (Asian release)', 'target', '-', 'own', 'own', 'own', 'profile 60', '-'),
    '0100EDF00E306000': ('SUPER ROBOT WARS X Premium Anime Song & Sound Edition (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F10009870000': ('ŌKAMI HD (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100F5101C890000': ('My Time at Sandrock (Asian release)', 'limit', '-', 'own,60,45,40,30,20', 'own,90,60,45,40,30,20', 'own,120,90,60,45,40,30,20', '-', 'high'),
    '0100FA30239FA000': ('Until Then (Japanese release)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FF1011870000': ('Depixtion (another edition)', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100FFA0093E8000': ('FIFA 19', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010052A00B5D2000': ('LEGO Harry Potter Collection', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100BDB01A0E6000': ('EA SPORTS FC 24', 'target', '-', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'own,60,45,40,30,20,15', 'profile 30', '-'),
    '010034500641A000': ('Attack on Titan 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '010039B015CB6000': ('Eiyuden Chronicle: Rising', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
    '01004F8006A78000': ('Super Meat Boy', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '01007390285AE000': ('BUNNY GARDEN 2', 'target', '-', 'own', 'own', 'own', '60', '-'),
    '0100E9A00CB30000': ('DYNASTY WARRIORS 8: Xtreme Legends Definitive Edition', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '010016A00AEC0000': ('WARRIORS OROCHI 4 Ultimate', 'limit', '-', 'own,60,45,40,30,20', 'own,60,45,40,30,20', 'own,60,45,40,30,20', '-', '-'),
    '0100BA101712A000': ('Ooblets', 'limit', '-', 'own,60,30', 'own,60,30', 'own,60,30', '-', '-'),
}

if __name__ == '__main__':
    unittest.main()
