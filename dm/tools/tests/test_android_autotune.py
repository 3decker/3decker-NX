"""3DECKER-NX: AutoTune (AutoTune.java, its rule in AutoTunePolicy.java) and the battery draw of a session (SessionStats, BatteryPower.java): the JVM part runs
android/app/src/jvmtest's AutoTuneJvmTest (skipped without a JDK); the wiring part checks that the launcher, the Heat guard, Battery saver and the engine use them.
The engine's pure parts (vka_pace.h vkpace_battery, vkpace_fgauto_step) are checked by dm/host/tests/t_android_pace.c."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # run as a script with python -I
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/AutoTuneJvmTest.java'
VK = REPO / 'dm/gfx/vk_android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_policy_and_battery(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'AutoTunePolicy.java'), str(JAVA / 'BatteryPower.java'), str(TEST)],
                            capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.AutoTuneJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


class Wiring(unittest.TestCase):
    def read(self, p): return Path(p).read_text(encoding='utf-8')

    def test_launcher(self):
        act = self.read(JAVA / 'GameActivity.java')
        self.assertIn('AutoTune.newRun(id, genv);', act)
        self.assertIn('AutoTune.start(this, ui, autoHost,', act)
        tg = self.read(JAVA / 'ThermalGuard.java')
        self.assertIn('if (AutoTune.active(c) && (from == 0 || AutoTune.holdsRes())) {', tg)   # the Heat guard leaves its steps to AutoTune
        at = self.read(JAVA / 'AutoTune.java')
        self.assertIn('Compat.headroom(pm, 30)', at)   # the 30 s forecast
        self.assertIn('ThermalGuard.lowerOne(c,', at)
        self.assertIn('"DM_VK_GPU_FLOOR", down ? "0"', at)
        self.assertIn('"DM_LSFG_AUTO_BELOW", want ? "50" : "0"', at)
        self.assertIn('getBoolean(KEY, false)', at)   # off until a phone A/B on battery
        saver = self.read(JAVA / 'BatterySaver.java')
        self.assertIn('if (smart) env.add("DM_VK_POWER_SAVE=1")', saver)   # Battery saver alone keeps what it had, plus frame generation's pause
        self.assertIn('if (on && smart) env.add("DM_VK_ADPF_EFFICIENT=1")', saver)
        self.assertIn('if (on && smart) env.add("DM_LSFG_AUTO_BELOW=50")', saver)
        self.assertIn('env.add("DM_LSFG_AUTO_BELOW=50")', self.read(JAVA / 'BatterySaver.java'))
        self.assertIn('power.put(m);', self.read(JAVA / 'SessionStats.java'))
        ss = self.read(JAVA / 'BatteryPower.java')
        for k in ('"watts"', '"wh10"', '"batt_c"'):
            self.assertIn(k, ss)
        self.assertIn('static native String perfStatus();', self.read(JAVA / 'Native.java'))
        self.assertIn('Java_dev_nxnative_android_Native_perfStatus', self.read(REPO / 'android/app/src/main/cpp/nxlaunch.c'))

    def test_engine(self):
        perf = self.read(VK / 'vka_perf.c')
        self.assertIn('int nxhost_perf_status(char *buf, int n)', perf)
        self.assertIn('VKA_ENV("DM_VK_PACE_POWER", 0)', perf)
        self.assertIn('VKA_ENV("DM_VK_ADPF_BG", api >= 35 && VKA_ENV("DM_VK_POWER_SAVE", 0) > 0)', perf)
        fg = self.read(VK / 'vka_framegen.c')
        self.assertIn('VKA_ENV("DM_LSFG_AUTO_BELOW", 0)', fg)
        self.assertIn('return atomic_load(&g_on) > 0 && !atomic_load(&g_auto_paused);', fg)
        pso = self.read(VK / 'vka_pso.c')
        self.assertEqual(pso.count('vka_perf_bg_thread();   //'), 6)
        self.assertNotIn('"vk-psoprep"); vka_perf_bg_thread', pso)   # the start-up preparation the player waits for keeps its cores


if __name__ == '__main__':
    unittest.main()
