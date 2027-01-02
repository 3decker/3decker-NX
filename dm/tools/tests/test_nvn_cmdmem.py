"""Command memory (dm/gfx/nvn/hle_nvn.c, nvn_cmdmem.h): dm/host/tests/t_nvn_cmdmem.c with the host's own code cut out as its Makefile does, on any PC with a C compiler.
Among its cases, DM_NVN_CMD_OVERFLOW_HOST (Sniper Elite 4) and DM_NVN_CTL_MEM (SnowRunner). And the replay's side of that game: DM_VK_COPY_STRIDE_RESET in both replays."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
NVN = REPO / 'dm/gfx/nvn'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)

CHOICE = '''package dev.nxnative.android;
import java.util.*;
final class Choice {
    static final class Context {}
    static final class Store {   // SharedPreferences
        final Map<String, Boolean> m = new HashMap<>();
        boolean getBoolean(String k, boolean d) { return m.containsKey(k) ? m.get(k) : d; }
        Store edit() { return this; }
        Store putBoolean(String k, boolean v) { m.put(k, v); return this; }
        boolean commit() { return true; }
    }
    static Store store = new Store(); static String col;
    static Store of(Context c) { return store; }
    static String gameKey(String key, String titleId) { return key + "@" + titleId; }
    static String rec(Context c, String titleId, String setting) { return Recommend.values(Recommend.parse(col), new HashMap<>()).get(setting); }
@OWN@
    static boolean after(boolean... taps) { store = new Store(); for (boolean t : taps) gameOption(null, "G", "DM_NVN_CTL_MEM", t); return gameOption(null, "G", "DM_NVN_CTL_MEM"); }
    public static void main(String[] a) { col = a.length > 0 ? a[0] : ""; System.out.println(after() + " " + after(true, false) + " " + after(false) + " " + after(true)); }
}
'''


def body():   # dm/host/tests/Makefile's sed
    s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8').replace('\r', '')
    s = s[s.index('\nstatic uint8_t *align8(') + 1:]; end = s.index('\nNVN(nvnCommandBufferIsRecording') + 1
    s = s[:s.index('\n', end) + 1]
    a = s.index('\nstatic int cmd_cb_fault(') + 1
    return s[:a] + s[s.index('\n}\n', a) + 3:]


class CommandMemory(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'cmdmem_body.h').write_text(body(), encoding='utf-8', newline='\n'); exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-but-set-variable', '-I', d, '-I', str(NVN), '-I', str(NVN / 'include'),
                            '-o', exe, str(REPO / 'dm/host/tests/t_nvn_cmdmem.c'), '-lpthread'], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_nvn_cmdmem: ok'), r.stdout + r.stderr)

    @unittest.skipUnless(CC, 'no C compiler')
    def test_last_calls(self):   # nvn_cmdlast.h: the calls a crash report lists
        with tempfile.TemporaryDirectory() as d:
            exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-o', exe, str(REPO / 'dm/host/tests/t_nvn_cmdlast.c')], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_nvn_cmdlast: ok'), r.stdout + r.stderr)

    def test_last_calls_wired(self):
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8'); c = (REPO / 'dm/host/crash.c').read_text(encoding='utf-8')
        self.assertEqual(c.count('nvn_cmd_last_say(null_from_name);'), 1); self.assertEqual(s.count('\nvoid nvn_cmd_last_say('), 1)
        for k in ('INIT', 'CALLBACK', 'ADD_CMD', 'ADD_CTL', 'BEGIN', 'END', 'IS_REC', 'CMD_USED', 'CMD_FREE', 'CMD_SIZE', 'CTL_USED', 'CTL_FREE', 'CTL_SIZE'): self.assertRegex(s, rf'CMD_LAST\([^;]*CL_{k}\b', k)

    def test_overflow_values(self):
        """An option row passes only 1: DM_NVN_CMD_OVERFLOW_ALL=1 is the value 2, for the two games whose callback for more memory stops them; the others keep 1"""
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8')
        self.assertIn('int v = e ? atoi(e) : 0; g_cmd_ovh = v > 1 || (a && atoi(a) > 0) ? 2 : v > 0;', s)
        have = {k: {g.parent.name for g in (REPO / 'dm/games').glob('*/game.tsv') if f'\nrecommend\tany\toption.{k}=on' in g.read_text(encoding='utf-8')} for k in ('DM_NVN_CMD_OVERFLOW_ALL', 'DM_NVN_CMD_OVERFLOW_HOST')}
        self.assertEqual(have['DM_NVN_CMD_OVERFLOW_ALL'], {'0100FFA0093E8000', '0100216014472000'})
        self.assertFalse(have['DM_NVN_CMD_OVERFLOW_ALL'] & have['DM_NVN_CMD_OVERFLOW_HOST']); self.assertIn('010007B010FCC000', have['DM_NVN_CMD_OVERFLOW_HOST'])

    def test_control_memory_is_off_but_for_snowrunner(self):
        """Off in the host; SnowRunner has it on by a recommendation (not proven: its README), which a choice of the player's own beats. Its text and its README say so"""
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8'); self.assertIn('getenv("DM_NVN_CTL_MEM"); g_ctl_mem = e && atoi(e) > 0;', s)
        g = (REPO / 'dm/games/0100FBD013AB6000/game.tsv').read_text(encoding='utf-8')
        text = re.search(r'(?m)^option\tDM_NVN_CTL_MEM\t[^\t]+\t([^\t]+)\trestart$', g).group(1)
        for say in ('On for now', 'Not proven', 'turn it off'): self.assertIn(say, text)
        self.assertIn('On by default since 2.1.9, and not proven', (REPO / 'dm/games/0100FBD013AB6000/README.md').read_text(encoding='utf-8'))
        have = {f.parent.name for f in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'(?m)^recommend\t.*DM_NVN_CTL_MEM', f.read_text(encoding='utf-8'))}
        self.assertEqual(have, {'0100FBD013AB6000'}); self.assertIn('\nrecommend\tany\toption.DM_NVN_CTL_MEM=on\n', g)
        jp = (REPO / 'dm/games/01003310159F8000/game.tsv').read_text(encoding='utf-8')   # the Japanese release: still off, with the text of an option to try
        self.assertIn('\noption\tDM_NVN_CTL_MEM\tLoading crash (test)\tTry it if the game closes while loading.', jp)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_a_players_choice_stays(self):
        """Prefs.gameOption's own two lines and Recommend, with each release's real recommend column: never touched = the recommendation, on then off = off, off = off, on = on"""
        sys.path[:0] = [str(REPO / 'dm/tools'), str(REPO / 'dm/games')]
        import game, recommend
        own = [l for l in (JAVA / 'Prefs.java').read_text(encoding='utf-8').splitlines() if re.match(r'    static (boolean|void) gameOption\(', l)]; self.assertEqual(len(own), 2)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'Choice.java').write_text(CHOICE.replace('@OWN@', '\n'.join(own)), encoding='utf-8', newline='\n')
            (d / 'BuildConfig.java').write_text('package dev.nxnative.android; public final class BuildConfig { public static final String NX_PROFILES = "", NX_FLAVOR = "standard"; }', encoding='utf-8')
            srcs = [JAVA / f'{n}.java' for n in ('Recommend', 'FrameCap', 'Upscalers', 'Readiness', 'Profile', 'SettingKeys')] + [JAVA.parents[1] / 'peanuts/online/OnlineEnv.java', d / 'Choice.java', d / 'BuildConfig.java']
            r = javarun.run(['javac', '-d', str(d / 'c'), *map(str, srcs)], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for tid, want in (('0100FBD013AB6000', 'true false false true'), ('01003310159F8000', 'false false false true')):
                r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.nxnative.android.Choice', recommend.column(game.load(tid))], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, want), tid + r.stderr)

    def test_copy_strides_start_with_the_command_buffer(self):
        for t in ('vk_android', 'vk_android_mali'):
            s = (REPO / 'dm/gfx' / t / 'vka_exec.c').read_text(encoding='utf-8')
            self.assertIn('if (VKA_ENV("DM_VK_COPY_STRIDE_RESET", 0) > 0) S.copy_stride = S.copy_img_stride = 0;', s, t)   # off unless asked
            for f, n in (('void vka_rp_exec(', 1), ('int vka_rp_exec_pk(', 1), ('int vka_rp_resume(', 0)):   # a resume goes on with the same buffer
                b = s[s.index('\n' + f):]; self.assertEqual(b[:b.index('\n}\n')].count('copy_stride_start();'), n, f'{t} {f}')


if __name__ == '__main__': unittest.main()
