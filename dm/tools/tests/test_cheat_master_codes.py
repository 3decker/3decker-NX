"""A master code runs only once a cheat is on (cheats_master.h), and the one known to crash Kirby and the Forgotten Land 1.1.0 stays off. pass_runs and the line that wakes the master codes
run as written over stand-ins. Skipped without a C compiler."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[2] / 'host'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
MAIN = r"""
#include <stdio.h>
#include "cheats_master.h"
typedef struct { const char *name; int master, on, broken, dead, label; } cheat_t;
static cheat_t g_cheat[4]; static int g_ncheat, g_safe;
@CUT@
static void pass(const char *what) {
    @WAKE@
    printf("%s:", what); for (int h = 0; h < 2; h++) for (int i = 0; i < g_ncheat; i++) if (pass_runs(&g_cheat[i], h)) printf(" %s", g_cheat[i].name); printf("\n");
}
int main(void) {
    g_cheat[0] = (cheat_t){"Mastercode", 1, 1}; g_cheat[1] = (cheat_t){"60 FPS", 1, 1}; g_cheat[2] = (cheat_t){"Coins"}; g_ncheat = 3;
    pass("none on"); g_cheat[2].on = 1; pass("one on"); g_cheat[2].on = 0; pass("off again");
    g_woken = 0; g_ncheat = 2; pass("no cheats in the file");
    uint32_t w[30] = {0x040A0000, 0x00808B20, 0xF9428009}; w[29] = 0x17F5168D;
    printf("%d %d %d\n", !!cm_wrong("A6CE40DC3AEDB1BE", w, 30), !!cm_wrong("D9BA7DB72FFAFECD", w, 30), !!cm_wrong("A6CE40DC3AEDB1BE", w, 3)); return 0;
}
"""
WANT = """none on: 60 FPS
one on: Mastercode 60 FPS Coins
off again: Mastercode 60 FPS
no cheats in the file: Mastercode 60 FPS
1 0 0
"""


@unittest.skipUnless(CC, 'no C compiler')
class MasterCodes(unittest.TestCase):
    def test_wait_for_a_cheat(self):
        s = (HOST / 'hle_cheats.c').read_text(encoding='utf-8')
        cut = ''
        for head, end in (('static int g_woken;', '\n'), ('static int plain_cheats(void)', '\n'), ('static int pass_runs(', '\n}\n')):
            a = s.index(head); cut += s[a:s.index(end, a) + len(end)]
        a = s.index('static void cheats_pass(void)'); a = s.index('    for (int i = 0; i < g_ncheat && !g_woken', a)
        self.assertLess(a, s.index('pn_pass_begin();', a))
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'; c.write_text(MAIN.replace('@CUT@', cut).replace('@WAKE@', s[a:s.index('\n', a)]), encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-w', '-I', str(HOST), '-o', str(exe), str(c)], check=True)
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout, WANT)


if __name__ == '__main__':
    unittest.main()
