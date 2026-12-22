"""3DECKER-NX: Game settings › Turnip render mode (TurnipMode.java with android/app/src/jvmtest's TurnipModeJvmTest): a per-game TU_DEBUG preset, only for a Turnip build,
put into the game's environment in GameActivity.settingsEnv (which the readiness check, the process's first Vulkan device, reads too) after the flushall option's line.
The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/TurnipModeJvmTest.java'
ES = REPO / 'android/app/src/main/assets/3decker-nx/i18n/es.tsv'


def read(p):
    return p.read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    def test_settings_env(self):
        s = read(SRC / 'GameActivity.java')
        body = s[s.index('private String settingsEnv('):]
        merge = 'TurnipMode.merge(env, Prefs.turnipMode(this, id));'
        self.assertLess(body.index('envFlags(env, "TU_DEBUG", "DM_VK_TU_FLUSHALL=1", "flushall"'), body.index(merge))
        self.assertLess(body.index(merge), body.index('fpsModeAtStart = onScreen('), 'inside settingsEnv')
        self.assertIn('drv != null && drv.turnip()', body[:body.index(merge)][-200:])

    def test_row_only_with_turnip(self):
        g = read(SRC / 'GameSettings.java')
        i = g.index('"Turnip render mode", v -> turnipMode(a, g, again)')
        self.assertIn('if (drv != null && drv.turnip())', g[i - 200:i])

    def test_reset_and_spanish(self):
        prefs = read(SRC / 'Prefs.java'); game_settings = prefs[prefs.index('static final String[] GAME_SETTINGS = {'):]; game_settings = game_settings[:game_settings.index('};')]
        self.assertIn('"tu_mode"', game_settings)   # Reset forgets it (no longer the last key: "battery_saver" came after it, 57bb92024)
        es = read(ES)
        mode = read(SRC / 'TurnipMode.java')
        labels = mode[mode.index('LABELS = {'):mode.index('};', mode.index('LABELS = {'))]
        for line in [l.strip().rstrip(',').strip('"') for l in labels.splitlines()[1:] if l.strip()]:
            self.assertIn('\n' + line + '\t', es, line)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class TurnipModeJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC / 'TurnipMode.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.TurnipModeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
