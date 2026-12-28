"""Where the null behind a crash came from, one line of the crash report (dm/host/null_from.h; SnowRunner's reports): dm/host/tests/t_null_from.c on any PC with a C compiler"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


class NullFrom(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-o', exe, str(REPO / 'dm/host/tests/t_null_from.c')], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_null_from: ok'), r.stdout + r.stderr)

    def test_wired(self):
        s = (REPO / 'dm/host/crash.c').read_text(encoding='utf-8'); on = s[s.index('\nstatic void on_crash('):]
        self.assertEqual(s.count('[dm] null from: '), 1); self.assertEqual(on.count('crash_null_from(sig, si, uc);'), 1)
        # past the gate (one thread, once) and the fault hooks (a fault that one of them serves is no crash), inside the part of a report the app sends
        for a, b in (('g_fault_hook[i](si->si_addr', 'crash_gate(sig);'), ('crash_gate(sig);', '[dm] CRASH sig=%d'), ('[dm] CRASH sig=%d', 'crash_null_from('), ('crash_null_from(', 'dm_backtrace(')):
            self.assertLess(on.index(a), on.index(b), (a, b))
        f = s[s.index('\nstatic void crash_null_from('):]; f = f[:f.index('\n}\n')]
        self.assertIn('si->si_addr >= 0x10000) return;', f); self.assertIn('.rd = plat_mem_read', f)
        # neither the game's instructions nor what its memory holds
        h = (REPO / 'dm/host/null_from.h').read_text(encoding='utf-8'); puts = re.findall(r'NF_PUT\((.*?)\);', h)
        self.assertGreater(len(puts), 8); self.assertFalse([p for p in puts if re.search(r'%0?8x|, w\)|, q\)|\)v\)', p)])


if __name__ == '__main__': unittest.main()
