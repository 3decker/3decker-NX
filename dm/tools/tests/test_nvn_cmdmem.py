"""Command memory (dm/gfx/nvn/hle_nvn.c, nvn_cmdmem.h): dm/host/tests/t_nvn_cmdmem.c with the host's own code cut out as its Makefile does, on any PC with a C compiler.
Among its cases, DM_NVN_CMD_OVERFLOW_HOST (Sniper Elite 4) and DM_NVN_CTL_MEM (SnowRunner). And the replay's side of that game: DM_VK_COPY_STRIDE_RESET in both replays."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
NVN = REPO / 'dm/gfx/nvn'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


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

    def test_control_memory_is_off(self):
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8'); self.assertIn('getenv("DM_NVN_CTL_MEM"); g_ctl_mem = e && atoi(e) > 0;', s)
        g = (REPO / 'dm/games/0100FBD013AB6000/game.tsv').read_text(encoding='utf-8')
        self.assertIn('\noption\tDM_NVN_CTL_MEM\t', g); self.assertNotRegex(g, r'(?m)^recommend\t.*DM_NVN_CTL_MEM')   # a test the player turns on

    def test_copy_strides_start_with_the_command_buffer(self):
        for t in ('vk_android', 'vk_android_mali'):
            s = (REPO / 'dm/gfx' / t / 'vka_exec.c').read_text(encoding='utf-8')
            self.assertIn('if (VKA_ENV("DM_VK_COPY_STRIDE_RESET", 0) > 0) S.copy_stride = S.copy_img_stride = 0;', s, t)   # off unless asked
            for f, n in (('void vka_rp_exec(', 1), ('int vka_rp_exec_pk(', 1), ('int vka_rp_resume(', 0)):   # a resume goes on with the same buffer
                b = s[s.index('\n' + f):]; self.assertEqual(b[:b.index('\n}\n')].count('copy_stride_start();'), n, f'{t} {f}')


if __name__ == '__main__': unittest.main()
