"""DM_VK_UB_EXTENT: a shadow of a uniform buffer and the check of the deferred updates over it take the bytes the shader reads, in both engines."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
HARNESS = r'''
#include <assert.h>
#include <string.h>
#include "vka_ubext.h"
typedef struct { uint32_t inst_bind; vkue_tab ubext; } vka_shader;
static int g_on, g_inst;
static int VKA_ENV(const char *k, int d) { assert(d == 0); if (!strcmp(k, "DM_VK_INSTANCE")) return g_inst; assert(!strcmp(k, "DM_VK_UB_EXTENT")); return g_on; }
CLAMP
int main(void) {
    vka_shader s = {0, {{3}, {144}, 1}}, v = s, none = {0}; v.inst_bind = 1;
    assert(ub_clamp(&s, 3, 65536) == 65536);   // off
    g_on = 1;
    assert(ub_clamp(&s, 3, 65536) == 144 && ub_clamp(&s, 3, 64) == 64 && ub_clamp(&s, 4, 65536) == 65536);   // never more than the game bound; another binding
    assert(ub_clamp(&none, 3, 65536) == 65536 && ub_clamp(NULL, 3, 65536) == 65536 && ub_clamp(&v, 3, 65536) == 65536);
    g_inst = 1; assert(ub_clamp(&s, 3, 65536) == 65536);   // instanced runs read the blocks of other draws through one descriptor
    return 0;
}
'''


class UbExtent(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_both_engines(self):
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                src = (ROOT / 'dm/gfx' / engine / 'vka_draw.c').read_text(encoding='utf-8')
                body = lambda head: re.search(r'^static ' + head + r'\(.*?^}$', src, re.M | re.S)[0]
                c = Path(tmp) / 't.c'; c.write_text(HARNESS.replace('CLAMP', body('uint64_t ub_clamp')), encoding='utf-8')
                subprocess.run(['cc', '-Wall', '-Werror', '-Wno-unused-function', '-I', str(ROOT / 'dm/gfx/vk_android'), str(c), '-o', str(c.with_suffix(''))], check=True)
                subprocess.run([str(c.with_suffix(''))], check=True)
                # the shadow has the size the overlap was looked for with, and the hazard check takes it after the rounding
                desc, hazard = body('int ubo_desc'), body('int ub_hazard')
                self.assertIn('ub_overlaps(addr, run && run < ext ? run : ext)', desc)
                self.assertIn('uint64_t sz = run && run < ext ? run : ext;', desc)
                self.assertLess(hazard.index('ub_grow(r[i].addr, r[i].size)'), hazard.index('sz = ub_clamp(sh[st], r[i].binding, sz);'))
                self.assertLess(hazard.index('sz = ub_clamp('), hazard.index('ub_overlaps(r[i].addr, sz)'))
                if engine == 'vk_android_mali':   # a place found for one shader is not kept for another that reads further
                    self.assertLess(desc.index('if (ext < size && ub_overlaps(addr, size)) { ce = NULL;'), desc.index('if (ce) *ce ='))


if __name__ == '__main__':
    unittest.main()
