"""3DECKER-NX: SettingKeys.java, one registry of the launcher's per-game settings. The lists that were written out by hand in five places (Prefs.GAME_SETTINGS
and RESET_ALSO, SettingsCode.KEYS, dev.peanuts.ctl.Settings.KEYS, Recommend.prefKeys, and the Switch 2 side's own GAME_SETTINGS) now come from it: each is
compared with the list it replaced, so nothing a player or adb sees changed. The Switch 2 side is vendored source built apart: its list is checked against the
registry's S2 rows. The JVM part is skipped without a JDK."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS
import setting_keys

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java'
NX = JAVA / 'dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SettingKeysJvmTest.java'
STUB = 'package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_PROFILES = "", NX_FLAVOR = ""; }\n'

# The hand-written lists as they stood before the registry (a32 at 30ee49175)
GAME_SETTINGS = ['window', 'fps_cap', 'gpu_driver', 'gpu_ts', 'pause_return', 'ndsr_choice2', 'ndsr_sharp', 'drs2', 'ram_saver', 'mem_level', 'save_states', 'decouple', 'hold60',
                 'full_vegetation', 'gsr2_clarity', 'dlss_sharp', 'dlss_mode', 'scene_res', 'res_preset', 'aspect', 'cheats', 'console_mode', 'res_scale', 'lsfg',
                 'tu_mode', 'res_scale_image', 'battery_saver']
RESET_ALSO = ['battery_mode', 'own_rate', 'pin_threads', 'cores_saver', 'rumble', 'stretch', 'zoompct', 'zoom', 'picture_size', 'crt_mode', 'picture_fx', 'distant_tex', 'picture_preset', 'heat_mode', 'auto_adjust_found', 'fps30', 'fps30_state', 'vk_skip_layers', 'vk_pso_async', 'vk_guest_pcache',
              'vk_instance', 'vk_classic_rp', 'mali_try', 'motion_pct', 'motion_invert', 'tilt_buttons', 'pad_map', 'lang']
SHARE = {'fps_cap': 'i', 'res_scale': 'i', 'console_mode': 'i', 'drs2': 'i', 'ndsr_choice2': 'i', 'ndsr_sharp': 'f', 'gsr2_clarity': 'i', 'dlss_sharp': 'i',
         'dlss_mode': 'i', 'scene_res': 's', 'res_preset': 's', 'ram_saver': 'b', 'mem_level': 'i', 'decouple': 'b', 'hold60': 'b', 'full_vegetation': 'b'}
CTL = ['console_mode', 'res_scale', 'upscaler', 'fps_cap', 'overlay', 'keep_screen_on', 'gpu_driver', 'fast_cores', 'hold60', 'bottom_screen_games', 'display',
       'menu_layout']
REC = {'res_preset': ['res_preset', 'scene_res', 'window'], 'driver': ['gpu_driver'], 'hold60': ['hold60'], 'fps_cap': ['fps_cap'], 'drs': ['drs2'],
       'vegetation': ['full_vegetation'], 'skip_layers': ['vk_skip_layers'], 'pso_async': ['vk_pso_async'], 'option.DM_FAST': ['opt_DM_FAST'], 'nothing': []}


def java_strings(src, name):
    m = re.search(name + r' = \{(.*?)\};', src, re.S)
    return re.findall(r'"([^"]+)"', m.group(1))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'BuildConfig.java').write_text(STUB, encoding='utf-8', newline='')
            srcs = [NX / f'{n}.java' for n in ('SettingKeys', 'FrameCap', 'SettingsCode', 'Recommend', 'Upscalers', 'DisplayMode', 'Readiness', 'Profile')] + \
                   [JAVA / 'dev/peanuts/online/OnlineEnv.java'] + [JAVA / 'dev/peanuts/ctl' / f'{n}.java' for n in ('Settings', 'Request', 'GameLive', 'Result', 'Json', 'ExitRecord', 'PcLink')]
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'c'), *map(str, srcs), str(t / 'BuildConfig.java'), str(TEST)], capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
            r = javarun.run(['java', '-cp', str(t / 'c'), 'dev.nxnative.android.SettingKeysJvmTest'], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
            cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    def test_reset_and_report(self):
        self.assertEqual(self.out['report'].split(','), GAME_SETTINGS)   # the report's list, in its order
        self.assertEqual(self.out['reset_also'].split(','), RESET_ALSO)

    def test_share_code(self):
        self.assertEqual(dict(kv.split(':') for kv in self.out['share'].split(',')), SHARE)   # a key added here would make older apps refuse new codes

    def test_adb(self):
        self.assertEqual(self.out['ctl'].split(','), CTL)

    def test_use_recommended(self):
        for s, keys in REC.items():
            for dlss in ('false', 'true'):
                self.assertEqual(self.out[f'rec {s} {dlss}'].split(',') if self.out[f'rec {s} {dlss}'] else [], keys, (s, dlss))
        self.assertEqual(self.out['rec upscaler false'], 'ndsr_choice2')
        self.assertEqual(self.out['rec upscaler true'], 'dlss_mode')

    def test_switch2_list_is_the_registry(self):
        s2 = (REPO / 's2/android/app/src/main/java/dev/nxnative/android/Prefs.java').read_text(encoding='utf-8')
        self.assertEqual(sorted(java_strings(s2, r'static final String\[\] GAME_SETTINGS')), sorted(self.out['s2'].split(',')))


class Registry(unittest.TestCase):
    def test_each_key_once_and_typed(self):
        src = setting_keys.SRC.read_text(encoding='utf-8')
        names = re.findall(r'''k\("(\w+)", ''', src)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(setting_keys.rows()), len(names), 'every row parsed')
        for n, (t, scope, _) in setting_keys.rows().items(): self.assertIn(t, 'ibfs?', n); self.assertIn(scope, ('GAME', 'GAME_ONLY', 'GLOBAL'), n)

    def test_types_match_the_readers(self):
        """A share-code type is the one the launcher reads the key with (a wrong one would be a crash at the next read)"""
        get = {'i': 'getInt', 'b': 'getBoolean', 'f': 'getFloat', 's': 'getString'}
        code = '\n'.join(p.read_text(encoding='utf-8') for p in NX.glob('*.java'))
        checked = 0
        for n, (t, _, flags) in setting_keys.rows().items():
            if 'S1' not in flags: continue
            calls = set(re.findall(r'(get(?:Int|Boolean|Float|String))\((?:Prefs\.)?gameKey\("' + n + '"', code))   # ScreenMode, ResScale and BatterySaver read gameKey(KEY, id)
            self.assertLessEqual(calls, {get[t]}, n)
            checked += bool(calls)
        self.assertGreater(checked, 25)

    def test_consumers_read_it(self):
        prefs = (NX / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('static final String[] GAME_SETTINGS = SettingKeys.keys(SettingKeys.S1 | SettingKeys.REPORT);', prefs)
        self.assertIn('for (String k : SettingKeys.keys(SettingKeys.S1 | SettingKeys.RESET)) e.remove(gameKey(k, titleId));', prefs)
        self.assertIn('if (k.startsWith("opt_") && k.endsWith(tail)) e.remove(k);', prefs)   # every option row of the game, an old profile's too
        self.assertIn('k.has(SettingKeys.S1 | SettingKeys.SHARE)', (NX / 'SettingsCode.java').read_text(encoding='utf-8'))
        self.assertIn('return SettingKeys.recKeys(setting, dlss);', (NX / 'Recommend.java').read_text(encoding='utf-8'))
        self.assertIn('KEYS = dev.nxnative.android.SettingKeys.ctlKeys();', (JAVA / 'dev/peanuts/ctl/Settings.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
