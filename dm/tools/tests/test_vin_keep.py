"""3DECKER-NX: DM_VK_VIN_KEEP (vka_draw.c vin_lost, both engines that run on Turnip): which pipeline binds make the vertex input state be set again, on a model of the command
buffer that follows Vulkan's rule (a bind keeps a dynamic state the new pipeline has, a mesh pipeline has no vertex input)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
TREES = ('dm/gfx/vk_android', 's2/dm/gfx/vk_android')
MAIN = r'''
#include <stdio.h>
#include <stdlib.h>
static int g_vin_keep, g_dyn_filter;
@FUNC@
int main(void) {
    for (int keep = 0; keep < 2; keep++) for (int filter = 0; filter < 3; filter++) {
        g_vin_keep = keep; g_dyn_filter = filter; srand(1);
        int have = -1, known = -1, stale = 1, pipe = -1, sets = 0, binds = 0, needed = 0;   // have: the vertex input the command buffer holds (-1: none), known: what the replay believes
        for (int i = 0; i < 20000; i++) {
            int p = rand() % 4 ? pipe < 0 ? 0 : pipe : rand() % 12, mesh = p >= 10, want = p % 3;   // twelve pipelines, two of them mesh, three layouts
            if (!filter || p != pipe) { pipe = p; binds++; if (mesh) have = -1; if (vin_lost(mesh)) stale = 1; }
            if (mesh) continue;
            if (have != want) needed++;
            if (stale || known != want) { have = known = want; sets++; }
            stale = 0;
            if (have != want) { printf("draw %d with layout %d, not %d\n", i, have, want); return 1; }
        }
        if (keep && filter == 1 ? sets != needed : sets <= needed) { printf("keep %d filter %d: %d sets, %d needed, %d binds\n", keep, filter, sets, needed, binds); return 1; }
    }
    return 0;
}
'''


class VinKeep(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_model(self):
        for t in TREES:
            s = (REPO / t / 'vka_draw.c').read_text(encoding='utf-8')
            with self.subTest(t), tempfile.TemporaryDirectory() as d:
                c, exe = Path(d) / 't.c', Path(d) / 't.exe'
                c.write_text(MAIN.replace('@FUNC@', re.search(r'^static inline int vin_lost\(int mesh\).*$', s, re.M)[0]), encoding='utf-8')
                subprocess.run([CC, '-std=gnu11', '-o', str(exe), str(c)], check=True)
                r = subprocess.run([str(exe)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_wiring(self):
        for t in TREES:
            s, p = ((REPO / t / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_pso.c'))
            self.assertIn('VKA_ENV("DM_VK_VIN_KEEP", 0) && V.driver_id == VK_DRIVER_ID_MESA_TURNIP', s)
            self.assertIn('if (vin_lost(mesh)) VB.vin_stale = 1;', s)
            self.assertIn('if (!k->vin_static && !mesh) P->dyn[nd++] = VK_DYNAMIC_STATE_VERTEX_INPUT_EXT;', p)   # what the rule rests on
            x = (REPO / t / 'vka_exec.c').read_text(encoding='utf-8') + (REPO / t / 'vka_drawtex.inc').read_text(encoding='utf-8')
            binds = [m.start() for m in re.finditer(r'vkCmdBindPipeline\(g_cb, VK_PIPELINE_BIND_POINT_GRAPHICS', x)]
            self.assertEqual(len(binds), 5 if t.startswith('s2') else 4)
            for b in binds: self.assertIn('vka_dyn_invalidate();', x[max(b - 3500, 0):b + 6000])   # every other pipeline in the draws' command buffer forgets all of it


if __name__ == '__main__':
    unittest.main()
