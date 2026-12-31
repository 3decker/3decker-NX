"""The launcher's recommended settings per phone (game.tsv recommend rows): Recommend.java with Profile's column 24 on the JVM (android/app/src/jvmtest's RecommendJvmTest),
dm/tools/recommend.py's check of every profile (build.gradle's recommendOf in Python: the same value lists, the same refusals), and that the settings, the start and the
log are wired to it. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools')); sys.path.insert(0, str(REPO / 'dm/games'))
import game   # noqa: E402
import recommend   # noqa: E402

SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/RecommendJvmTest.java'
FACTS = REPO / 'android/app/src/jvmtest/honor-pnm-n49.readiness.txt'
GRADLE = REPO / 'android/app/build.gradle'
FE = str(REPO / 'peanuts/tests/fixtures/profiles/fortunes-weave')   # PEANUTS: Fire Emblem Fortune's Weave's and Ocarina of Time's rows, fixtures (their
OOT = str(REPO / 'peanuts/tests/fixtures/profiles/ocarina')   # Switch 2 profiles are not carried); its rows: the driver on Qualcomm's own driver, the preset and vegetation on any Adreno (the no-stored-facts case)
STUB = '''package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_PROFILES = "";
    public static final String NX_FLAVOR = "standard";   // 3DECKER-NX: Readiness reads the APK flavor
}
'''


def java_list(src, name):
    m = re.search(name + r'\s*=\s*\{([^}]*)\}', src)
    body = m.group(1)
    return re.findall(r'"([^"]*)"', body) if '"' in body else [x.strip() for x in body.split(',')]


class Wiring(unittest.TestCase):
    def test_gradle_column(self):
        g = GRADLE.read_text(encoding='utf-8')
        self.assertIn('def recommendOf = { String game ->', g)
        self.assertIn('skipLayersOf(g), recommendOf(g)', g, 'the column after skip_layers (Profile column 24)')
        self.assertIn('p.recommend = c.length > 24 ? c[24] : "";', (SRC / 'Profile.java').read_text(encoding='utf-8'))

    def test_value_lists_agree(self):
        """build.gradle, dm/tools/recommend.py and Recommend.java take the same values, in the order of the launcher's own lists (the index is what is stored)"""
        g = GRADLE.read_text(encoding='utf-8')
        rec = (SRC / 'Recommend.java').read_text(encoding='utf-8')
        for py, jname in ((recommend.UPSCALERS, 'UPSCALERS'), (recommend.DLSS_MODES, 'DLSS_MODES'), (recommend.DRS, 'DRS_VALUES'), (recommend.CAPS, 'CAPS'), (recommend.PACE, 'PACE')):
            if jname in ('CAPS', 'PACE', 'UPSCALERS'): continue   # cut from FrameCap and Upscalers (below)
            self.assertEqual(java_list(rec, jname), py, jname)
        for py in (recommend.UPSCALERS, recommend.DLSS_MODES, recommend.DRS, recommend.CAPS, recommend.PACE):
            self.assertIn('[' + ', '.join(f"'{v}'" for v in py) + ']', g, f'build.gradle takes {py}')
        # 3DECKER-NX: the caps in words are cut from FrameCap's lists (test_android_frame_cap checks targetBase [0, 60, 30, 20, 15] and paceBase [0, 45, 40, 30, 20])
        self.assertIn('CAPS = FrameCap.words(FrameCap.targetBase(), "own");', rec)
        self.assertIn('PACE = FrameCap.words(FrameCap.paceBase(), "60");', rec)
        self.assertEqual(recommend.CAPS, ['own' if v == 0 else str(v) for v in (0, 60, 30, 20, 15)])
        self.assertEqual(recommend.PACE, ['60' if v == 0 else str(v) for v in (0, 45, 40, 30, 20)])
        self.assertIn('"' + '", "'.join(recommend.FACTS) + '"', rec)
        self.assertIn('[' + ', '.join(f"'{v}'" for v in recommend.FACTS) + ']', g)
        for p in recommend.FACT_PREFIXES: self.assertIn(f'"{p}"', rec); self.assertIn(f"'{p}'", g)
        # the launcher's lists, index for index
        # 3DECKER-NX: one table of the Upscaler's choices (Upscalers: word, label, DM_VK_NDSR); Recommend, GameUpscaler and adb's list read it
        rows = re.findall(r'new Mode\("(\w+)", "([^"]+)", (\d)\)', (SRC / 'Upscalers.java').read_text(encoding='utf-8'))
        self.assertEqual([w for w, _, _ in rows], recommend.UPSCALERS)
        self.assertEqual([int(n) for _, _, n in rows], [3, 1, 2, 0, 4], 'DM_VK_NDSR of each stored choice, as before')
        self.assertIn('UPSCALERS = Upscalers.WORDS;', rec)
        self.assertIn('MODES = Upscalers.LABELS;', (SRC / 'GameUpscaler.java').read_text(encoding='utf-8'))
        self.assertIn('NDSR = Upscalers.NDSR;', (SRC / 'GameUpscaler.java').read_text(encoding='utf-8'))
        self.assertIn('UPSCALERS = Arrays.asList(dev.nxnative.android.Upscalers.WORDS);', (SRC.parents[1] / 'peanuts/ctl/Settings.java').read_text(encoding='utf-8'))
        modes = [label for _, label, _ in rows]
        for word, label in zip(recommend.UPSCALERS, modes):
            self.assertTrue(label.lower().replace(' ', '').startswith({'nearest': 'nearest', 'bilinear': 'bilinear', 'fsr1': 'fsr1', 'native': 'native', 'sgsr1': 'sgsr1'}[word]), (word, label))
        dl = java_list((SRC / 'DlssTune.java').read_text(encoding='utf-8'), 'MODE_NAMES')
        self.assertEqual([x.split(' (')[0].lower().replace(' ', '').replace('.1', '') for x in dl], recommend.DLSS_MODES)
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        self.assertEqual([x.rstrip('%').lower() for x in java_list(prefs, 'DRS_NAMES')], recommend.DRS)
        # cut from FrameCap.RATES (test_android_frame_cap.py checks the values: 0, 60, 30, 20, 15 and 0, 45, 40, 30, 20, index for index with CAPS and PACE)
        self.assertIn('static final int[] FPS_CAPS = FrameCap.targetBase();', prefs)
        self.assertIn('static final int[] PACE_CAPS = FrameCap.paceBase();', prefs)

    def test_settings_and_start(self):
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        for getter in ('Recommend.VEGETATION), true)', 'Recommend.OPTION + env), false)', 'Recommend.HOLD60), false)', 'Recommend.SKIP_LAYERS), false)', 'Recommend.PSO_ASYNC), true)',   # PEANUTS(upstream-candidate)
                       'Integer r = recCap(c, titleId);', 'rec(c, titleId, Recommend.DRS)', 'rec(c, titleId, Recommend.RES_PRESET)'):
            self.assertIn(getter, prefs, 'a getter whose default is the recommendation')
        self.assertIn('Recommend.UPSCALERS, Prefs.rec(c, titleId, Recommend.UPSCALER)', (SRC / 'GameUpscaler.java').read_text(encoding='utf-8'))
        self.assertIn('Recommend.DLSS_MODES, Prefs.rec(c, titleId, Recommend.UPSCALER)', (SRC / 'GameUpscaler.java').read_text(encoding='utf-8'))
        self.assertIn('if (s == null) s = Prefs.recommendedDriver(c, titleId);', (SRC / 'GpuDriver.java').read_text(encoding='utf-8'))
        self.assertNotIn('putString(gameKey(', prefs.split('---- Recommended settings')[1].split('static void backToRecommended')[0], 'a recommendation is never stored')
        act = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('Native.note(Recommend.logLine(Prefs.recStates(this, id)));', act)
        self.assertIn('Prefs.rememberFacts(this, probedChoice, vulkan);', act)
        hold = act.split('private boolean readinessHold(', 1)[1].split('\n    }', 1)[0]   # PEANUTS: scope the order to this probe
        env = hold.index('settingsEnv(id, pack, genv);')
        self.assertLess(hold.index('Prefs.pinDriver(this, id);'), env)
        self.assertLess(env, hold.index('Native.readiness(denv)'))
        self.assertIn('Prefs.chosenFpsCap(this, id)', act)
        self.assertIn('Prefs.rememberFacts(app,', (SRC / 'ReadinessActivity.java').read_text(encoding='utf-8'))
        gs = (SRC / 'GameSettings.java').read_text(encoding='utf-8')
        self.assertIn('"Recommended for this phone"', gs); self.assertIn('"Use recommended"', gs); self.assertIn('Prefs.backToRecommended(a, id)', gs)
        self.assertIn('Recommend.line(states,', gs); self.assertIn('"Recommended: " + Prefs.recName(', gs); self.assertIn('Recommend.changedLine(', gs)
        self.assertNotIn('Default · ', gs, 'rows show their value alone')
        self.assertNotIn('Recommended · ', gs)
        self.assertIn('"Default (Settings: "', gs, "a list's first choice still says Default")
        for s in ('RES_PRESET', 'DRIVER', 'UPSCALER', 'HOLD60', 'FPS_CAP', 'DRS', 'VEGETATION', 'SKIP_LAYERS', 'PSO_ASYNC'):   # PEANUTS(upstream-candidate)
            self.assertIn(f'track(recRows, Recommend.{s}, ', gs, f'{s}: its row carries the tag')
        for t in ('fullVegetation', 'skipLayers', 'hold60', 'psoAsync'): self.assertIn(f'Prefs.{t}(a, id, on); refresh[0].run();', gs, f'{t}: the tag follows a toggle')   # PEANUTS(upstream-candidate)
        ui = (SRC / 'Ui.java').read_text(encoding='utf-8')
        self.assertIn('static TextView tag(Context c, CharSequence s, boolean warn)', ui)
        self.assertIn('R.color.bn_warn_tint', ui)


class Rows(unittest.TestCase):
    def test_every_profile(self):
        for g in game.all_games(): recommend.column(g)   # raises on a bad row

    def test_fire_emblem(self):
        self.assertEqual(recommend.column(game.load(FE)), 'driver.id=8,driver.version&0xffc00000=0x80000000,driver.version&0x3ff000<0x320000|driver=18;any|upscaler=fsr3')

    def test_demon_slayer_2(self):
        """3DECKER-NX: occlusion queries off on PowerVR's driver (VkDriverId 7) alone (issue #154); the JVM test reads the same column per driver"""
        self.assertEqual(recommend.column(game.load('0100AD80208A8000')), 'driver.id=8|driver=18;driver.id=7|option.DM_VK_NO_OCCLUSION=on')

    def test_refusals(self):
        g = game.load(OOT)   # Ocarina of Time: presets, options, vegetation, skip_layers, a frame step (PEANUTS: the fixture)
        ok = lambda *w: recommend.check_row(g, list(w))
        self.assertEqual(ok('any', 'res_preset=performance', 'upscaler=sgsr1', 'hold60=on'), 'any|res_preset=performance upscaler=sgsr1 hold60=on')
        self.assertTrue(ok('feature.meshShader=0', 'vegetation=off', 'skip_layers=on', 'pso_async=off'))   # PEANUTS(upstream-candidate)
        self.assertTrue(ok('gpu.device&0xff000000=0x44000000,vk.api>=1.3', 'fps_cap=30'))
        for bad in (('any',), ('any', 'upscalr=sgsr1'), ('any', 'upscaler=gsr2'), ('any', 'res_preset=ultra'), ('any', 'hold60=yes'), ('any', 'drs=40'),
                    ('driver.name=Turnip', 'upscaler=sgsr1'), ('gpu.name=Adreno', 'upscaler=sgsr1'), ('driver.id==8', 'upscaler=sgsr1'), ('any', 'driver=turnip'),
                    ('any', 'driver=18', 'upscaler=sgsr1'), ('any', 'option.DM_NOPE=on'), ('any', 'pso_async=2'), ('any', 'upscaler')):   # PEANUTS(upstream-candidate)
            with self.assertRaises(recommend.Error, msg=bad): ok(*bad)
        fe = game.load(FE)   # the DLSS stand-in's modes, no presets
        self.assertTrue(recommend.check_row(fe, ['any', 'upscaler=gsr2']))
        for bad in (('any', 'upscaler=sgsr1'), ('any', 'res_preset=quality'), ('any', 'vegetation=off')):
            with self.assertRaises(recommend.Error, msg=bad): recommend.check_row(fe, list(bad))

    def test_rows_cite_notes(self):
        """Each row has the comment above it that says where its fact is measured (a game note or peanuts-docs/reference)"""
        for g in game.all_games():
            lines = (g.dir / 'game.tsv').read_text(encoding='utf-8').splitlines()
            for i, l in enumerate(lines):
                if l.startswith('recommend\t'):
                    above = lines[i - 1] if i else ''
                    j = i - 1
                    while j >= 0 and lines[j].startswith('#'): j -= 1
                    block = ' '.join(lines[j + 1:i])
                    self.assertTrue(above.startswith('#') and ('README.md' in block or 'peanuts-docs/reference' in block), f'{g.id}: {l}')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class RecommendJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'stub').mkdir()
            (d / 'stub/BuildConfig.java').write_text(STUB, encoding='utf-8', newline='')
            srcs = [SRC / f'{n}.java' for n in ('Recommend', 'FrameCap', 'Upscalers', 'Readiness', 'Profile', 'SettingKeys')] + [REPO / 'android/app/src/main/java/dev/peanuts/online/OnlineEnv.java']   # PEANUTS: Readiness reads OnlineEnv
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), *map(str, srcs), str(TEST), str(d / 'stub/BuildConfig.java')],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.RecommendJvmTest', str(FACTS), recommend.column(game.load(FE)), recommend.column(game.load(OOT)),
                             recommend.column(game.load('0100AD80208A8000'))], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
