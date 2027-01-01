"""PEANUTS: DM_VK_TU_FLUSHALL=1 (a game option) is TU_DEBUG=flushall in the game's environment: GameActivity.settingsEnv adds it after the option lines, and the readiness
check, which makes the process's first Vulkan device (when Turnip reads TU_DEBUG), takes settingsEnv before the user's lines, so a TU_DEBUG line of theirs wins."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ACT = REPO / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java'
LINE = 'envFlags(env, "TU_DEBUG", "DM_VK_TU_FLUSHALL=1", "flushall", "DM_VK_TU_NO_LRZ_FC=1", "nolrzfc", "DM_VK_TU_SYSMEM=1", "sysmem", "DM_VK_TU_NOUBWC=1", "noubwc");'   # one TU_DEBUG line for the four options
PREAMBLE = 'envFlags(env, "IR3_SHADER_DEBUG", "DM_VK_IR3_NOPREAMBLE=1", "nopreamble", "DM_VK_TU_LATE_PREAMBLE=1", "noearlypreamble");'
MERGE = 'TurnipMode.merge(env, Prefs.turnipMode(this, id));'
HELPER = '''    static void envFlags(List<String> env, String var, String... pairs) {
        List<String> flags = new ArrayList<>();
        for (int k = 0; k + 1 < pairs.length; k += 2) if (env.contains(pairs[k])) flags.add(pairs[k + 1]);
        if (!flags.isEmpty()) env.add(var + "=" + String.join(",", flags));
    }'''


class TuFlushall(unittest.TestCase):
    def test_settings_env_adds_it_after_the_option_lines(self):
        s = ACT.read_text(encoding='utf-8')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index('prof.optionsEnv('), body.index(LINE))
        self.assertLess(body.index(LINE), body.index('fpsModeAtStart = onScreen('), 'the line is inside settingsEnv')

    def test_settings_env_adds_the_late_preamble_after_the_option_lines(self):
        s = ACT.read_text(encoding='utf-8')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index('prof.optionsEnv('), body.index(PREAMBLE))
        self.assertLess(body.index(PREAMBLE), body.index('fpsModeAtStart = onScreen('), 'the line is inside settingsEnv')

    def test_one_line_per_variable_and_turnip_mode_joins_it(self):
        s = ACT.read_text(encoding='utf-8')
        self.assertIn(HELPER, s, 'one VAR=flag,flag line, none when no option is on')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index(LINE), body.index(MERGE), 'Turnip render mode folds the options\' TU_DEBUG line into its own, so it comes after')
        self.assertNotIn('env.add("TU_DEBUG=', body.split('fpsModeAtStart = onScreen(')[0], 'no second TU_DEBUG line: the last one is the one Turnip gets')
        self.assertNotIn('env.add("IR3_SHADER_DEBUG=', body.split('fpsModeAtStart = onScreen(')[0], 'no second IR3_SHADER_DEBUG line')

    def test_noubwc_is_recommended_on_the_adreno_840_with_turnip_only(self):
        rows = [(g.parent.name, l.rstrip('\n').split('\t')) for g in (REPO / 'dm/games').glob('*/game.tsv') for l in g.read_text(encoding='utf-8').splitlines() if 'DM_VK_TU_NOUBWC' in l and l[0] != '#']
        self.assertEqual([(g, r[:2]) for g, r in rows if r[0] == 'option'], [('0100B1A00D8CE000', ['option', 'DM_VK_TU_NOUBWC'])])
        self.assertEqual([r[1:] for _, r in rows if r[0] == 'recommend'], [['driver.id=18,gpu.vendor=0x5143,gpu.device&0xffffff00=0x44050a00', 'option.DM_VK_TU_NOUBWC=on']])

    def test_readiness_check_takes_it_before_the_user_lines(self):
        s = ACT.read_text(encoding='utf-8')
        hold = s[s.index('private boolean readinessHold('):]
        self.assertLess(hold.index('settingsEnv(id, pack, genv);'), hold.index('genv.addAll(quietEnv(new File(files, "env.txt")));'))
        self.assertLess(hold.index('genv.addAll(envLines(Prefs.gameEnv(this, id)));'), hold.index('Readiness.gameEnv(genv, PROTECTED)'))


if __name__ == '__main__':
    unittest.main()
