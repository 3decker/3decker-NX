"""The targets set again that the mesh look-ahead steps past (vka_exec.c memu_same_rt) are those that leave the pass open (vka_draw.c vka_rp_set_rt): by record, and with
DM_VK_RT_SERIAL by the textures' serials and their views."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

GFX = Path(__file__).resolve().parents[2] / 'gfx'

HEAD = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "nvn_obj.h"
#include "vka_rtown.h"
typedef struct { int on, cont; } vkpb_as;
static int serial, keep = 1, ccross = 1;
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_RT_SERIAL") ? serial : (d))
#define VLOGQ(...) ((void)0)
static struct { int on, has_rt, swrite, rt_cont, bar_pending; p_set_rt rt; } R; static vkpb_as g_as;
static struct { int has_rt; p_set_rt rt; } S;
static int memu_ccross(void) { return ccross; }
static int vka_pass_keep(void) { return keep; }
'''
MAIN = r'''
static int stays(const p_set_rt *open, const p_set_rt *set) {   // the pass over open goes on after set
    memset(&R, 0, sizeof R); R.on = R.has_rt = 1; R.rt = *open; g_rp_key = serial ? vka_rtkey_of(open, 1) : (vka_rtkey){0};
    vka_rp_set_rt(set); return R.rt_cont;
}
int main(void) {
    enum { N = 9 };
    static tex_t t[2][3]; for (int c = 0; c < 2; c++) for (int i = 0; i < 3; i++) t[c][i].serial = 10 + i;   // the same textures as two records hold them
    p_set_rt r[N]; memset(r, 0, sizeof r);
    for (int i = 0; i < N; i++) { r[i].n = 1; r[i].color[0] = &t[0][0]; r[i].depth = &t[0][2]; }
    r[1].color[0] = &t[1][0]; r[1].depth = &t[1][2];                      // another record of the same
    r[2].color[0] = &t[1][1];                                             // another texture
    r[3].n = 2; r[3].color[1] = &t[0][1];
    r[4].has_cview[0] = 1; r[4].cview[0].set_levels = 1; r[4].cview[0].base_level = 1; r[4].cview[0].nlevels = 1;
    r[5] = r[4]; r[5].color[0] = &t[1][0]; r[5].cview[0]._rsv = 7;        // the same view, other padding
    r[6] = r[4]; r[6].cview[0].base_level = 2;
    r[7].depth = NULL;
    r[8] = r[1]; r[8].has_dview = 1; r[8].dview.set_format = 1; r[8].dview.format = 3;
    int kept[2] = {0, 0}; S.has_rt = 1;
    for (serial = 0; serial < 2; serial++) for (int a = 0; a < N; a++) for (int b = 0; b < N; b++) {
        S.rt = r[a]; int same = memu_same_rt(&r[b]);
        assert(same == stays(&r[a], &r[b])); kept[serial] += same; if (a == b) assert(same);
    }
    assert(kept[0] == N && kept[1] == N + 4);                             // (0 and 1, 4 and 5, both ways)
    serial = 1; S.rt = r[0]; assert(memu_same_rt(&r[1]));
    S.has_rt = 0; assert(!memu_same_rt(&r[1])); S.has_rt = 1; keep = 0; assert(!memu_same_rt(&r[1]));
    return 0;
}
'''


@unittest.skipUnless(shutil.which('gcc'), 'no C compiler')
class SameTargets(unittest.TestCase):
    def test_as_the_pass(self):
        draw, exe = (GFX / 'vk_android/vka_draw.c').read_text(encoding='utf-8'), (GFX / 'vk_android/vka_exec.c').read_text(encoding='utf-8')
        cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
        code = (HEAD + cut(draw, 'static int view_same(', '// ---------- Classic render passes') + cut(draw, 'void vka_rp_set_rt(', '// A game barrier (nvnCommandBufferBarrier)') +
                cut(exe, 'static int memu_same_rt(', 'static int memu_stop_kind(') + MAIN)
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 't.c'
            c.write_text(code, encoding='utf-8')
            subprocess.run(['gcc', '-std=gnu11', '-Wno-unused-function', '-fsanitize=address,undefined', '-I', str(GFX / 'nvn'), '-I', str(GFX / 'nvn/include'), '-I', str(GFX / 'vk_android'),
                            '-I', str(GFX.parent / 'host'), str(c), '-o', str(c.with_suffix(''))], check=True)
            subprocess.run([str(c.with_suffix(''))], check=True)


if __name__ == '__main__':
    unittest.main()
