"""The free memory a game's preparation wants before it compiles (vka_psogate.h vkpg_import_reserve), in both of its passes: a share of the phone's, not 2 GiB on every phone."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import hostcc  # noqa: E402

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'


def function(name, sign):
    return re.search(r'^' + re.escape(sign) + r'.*?^}\n', (VK / name).read_text(encoding='utf-8'), re.M | re.S)[0]


MODEL = r'''
#include "vka_psogate.h"
#include <assert.h>
#include <string.h>
enum { VK_DRIVER_ID_QUALCOMM_PROPRIETARY = 8, VK_DRIVER_ID_MESA_TURNIP = 18 };
static struct { int driver_id; } V = {VK_DRIVER_ID_MESA_TURNIP};
static uint64_t total, avail; static int set = -1;
#define VKA_ENV(k, d) (set >= 0 && !strcmp(k, "DM_VK_PREWARM_MEM_MB") ? set : (d))
static int plat_maps_count(int *max) { *max = 65530; return 3000; }
static uint64_t mem_avail_mb(void) { return avail; }
static uint64_t vka_mem_total(void) { return total << 20; }
'''
MAIN = r'''
static int go(uint64_t t, uint64_t a) { total = t; avail = a; int c = vka_pso_prep_slots(4), p = pt_slots(4); assert(!c == !p); return c && p; }
int main(void) {
    assert(!go(11265, 2047) && go(11265, 2048));   // 12 GB: as before
    assert(!go(7393, 1477) && go(7393, 1478));     // 8 GB
    avail = 1900; assert(vka_pso_prep_slots(4) == 1 && pt_slots(4) == 1);   // under 2 GiB one at a time
    assert(!go(3620, 767) && go(3620, 768));
    set = 3000; assert(!go(7393, 2999) && go(7393, 3000));   // a value of the player's own stands
}
'''


class ImportReserve(unittest.TestCase):
    def test_both_passes(self):
        code = MODEL + function('vka_pso.c', 'int vka_pso_prep_slots(int limit) {') + function('vka_parts.inc', 'static int pt_slots(int limit) {') + MAIN
        with tempfile.TemporaryDirectory() as d:
            src, exe = Path(d, 't.c'), Path(d, 't')
            src.write_text(code, encoding='utf-8')
            hostcc.run(['cc', '-std=gnu11', '-w', '-I', VK, src, '-o', exe], check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
