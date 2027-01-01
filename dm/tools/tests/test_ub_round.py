"""DM_VK_UB_ROUND: ubo_desc binds a uniform buffer in the console's 256-byte units and ub_hazard tests the same size, in both engines."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "vka_ubround.h"
typedef void *VkBuffer; typedef uint64_t VkDeviceSize;
static struct { uint64_t ub_range; } V = {65536};
static int g_on; static uint64_t g_end, g_read_end;   // the end of the GPU's piece (0: not placed) and of what the CPU can read
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_VK_UB_ROUND") && d == 0); return g_on; }
static uint64_t vka_gpu_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { (void)b; (void)o; return !g_end || a >= g_end ? 0 : g_end - a < n ? g_end - a : n; }
static int cpu_read(uint64_t a, void *p, size_t n) { if (a + n > g_read_end) return 0; memset(p, 1, n); return 1; }
GROW
int main(void) {
    g_end = g_read_end = 0x20000;
    assert(ub_grow(0x1000, 0x40) == 0x40);   // off: the game's size
    g_on = 1;
    assert(ub_grow(0x1000, 0x40) == 0x100 && ub_grow(0x1000, 0x100) == 0x100 && ub_grow(0x1000, 0) == 0 && ub_grow(0x1000, 1 << 20) == 1 << 20);
    assert(ub_grow(0x1ff80, 0x40) == 0x40);   // the piece ends inside the unit
    g_end = 0; assert(ub_grow(0x1000, 0x40) == 0x100 && ub_grow(0x1ff80, 0x40) == 0x40);   // the CPU's bytes, and where they end
    return 0;
}
'''


class UbRound(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_both_engines(self):
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                src = (ROOT / 'dm/gfx' / engine / 'vka_draw.c').read_text(encoding='utf-8')
                grow = re.search(r'^static uint64_t ub_grow\(.*?^}$', src, re.M | re.S)[0]
                c = Path(tmp) / 't.c'; c.write_text(HARNESS.replace('GROW', grow), encoding='utf-8')
                subprocess.run(['cc', '-Wall', '-Werror', '-I', str(ROOT / 'dm/gfx/vk_android'), str(c), '-o', str(c.with_suffix(''))], check=True)
                subprocess.run([str(c.with_suffix(''))], check=True)
                # what is bound is what the deferred updates are tested against
                desc = re.search(r'^static int ubo_desc\(.*?^}$', src, re.M | re.S)[0]
                self.assertLess(desc.index('size = ub_grow(addr, size);'), desc.index('if (!size || size > V.ub_range)'))
                hazard = re.search(r'^static int ub_hazard\(.*?^}$', src, re.M | re.S)[0]
                self.assertIn(': ub_grow(r[i].addr, r[i].size);', hazard)


if __name__ == '__main__':
    unittest.main()
