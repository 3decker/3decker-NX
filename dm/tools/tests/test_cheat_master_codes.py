"""A master code runs only once a cheat is on (cheats_master.h), and the codes listed for a build they were not made for stay off (Kirby and the Forgotten Land 1.1.0, LEGO Star Wars: The Skywalker Saga 1.10.0). pass_runs and the line that wakes the master codes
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
    printf("%d %d %d\n", !!cm_wrong("A6CE40DC3AEDB1BE", w, 30), !!cm_wrong("D9BA7DB72FFAFECD", w, 30), !!cm_wrong("A6CE40DC3AEDB1BE", w, 3));
    // LEGO Star Wars: The Skywalker Saga: the eight codes listed for 1.10.0 (EC59...) that are FD65...'s, as {words, first place, first word, last word}; the last two lines: codes another list made for 1.10.0
    static const uint32_t k[][4] = {{48, 0x060DEB00, 0xB9447A60, 0x953F0EAF}, {24, 0x0311DE7C, 0x52800000, 0xD65F03C0}, {3, 0x060DEB3C, 1, 1}, {3, 0x060DEB40, 1, 1},
        {12, 0x04E66990, 0x2A0903F3, 0x2A0903E0}, {3, 0x041766A0, 0xD503201F, 0xD503201F}, {3, 0x01014450, 0x52801A49, 0x52801A49}, {8, 0x0509E158, 0x1E232842, 0x20000000},
        {48, 0x062EC800, 0xB9452A60, 0x95480DC3}, {3, 0x062EC83C, 1, 1}};
    for (unsigned i = 0; i < sizeof k / sizeof *k; i++) {
        uint32_t c[48] = {0x040A0000, k[i][1], k[i][2]}; c[k[i][0] - 1] = k[i][3];
        printf("%d%d ", !!cm_wrong("EC593A5F9552100A", c, k[i][0]), !!cm_wrong("FD65326219EC426C", c, k[i][0]));
    }
    printf("\n"); return 0;
}
"""
WANT = """none on: 60 FPS
one on: Mastercode 60 FPS Coins
off again: Mastercode 60 FPS
no cheats in the file: Mastercode 60 FPS
1 0 0
10 10 10 10 10 10 10 10 00 00 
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
