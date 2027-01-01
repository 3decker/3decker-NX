"""The reasons the replay statistics give for a pass that ended (vka_draw.c): a draw has a reason exactly when it needs the pass ended (bar_hazard), the reason names what it
samples, and a pass counts as opened again only over the same targets with nothing recorded between."""
from pathlib import Path
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'

HEAD = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "vka_passend.h"
#define VKA_NSTAGE 3
#define VKA_POOL_READS 1
#define DMSH_VK_BF_RW 1
#define DMSH_VK_BF_ATOMIC 2
enum { VKA_R_BUF, VKA_R_TEX, VKA_R_TBUF, VKA_R_GMEM_LOG };
typedef struct { int id; } vka_img; typedef struct { int gs_fx; } vka_shader; typedef struct { int rast_discard; } vka_dstate;
typedef struct { int what, tid; uint8_t dim, flags; } vka_res; typedef struct { int color, depth; } p_set_rt;
static struct { int n[VKA_NSTAGE], pool[VKA_NSTAGE]; vka_res r[VKA_NSTAGE][4]; } g_wk;
static struct { int on, has_rt, nci; p_set_rt rt; vka_img *cim[8]; uint8_t cslot[8]; unsigned wrote; } R;
static vka_img im[8];   // texture ID i is im[i]; 5 is the depth attachment
uint64_t vka_n_bar, vka_n_sbar, vka_memu_n_batches; static uint64_t ops, g_dispatches;
void vka_exec_counts(uint64_t *o, uint64_t *s, uint64_t *r) { *o = ops; *s = *r = 0; }
static int rt_same(const p_set_rt *a, int ha, const p_set_rt *b, int hb) { return ha && hb && a->color == b->color && a->depth == b->depth; }
int vka_tex_id_in_pass_rec(int id, uint8_t dim) { (void)dim; if (id == 5) return 2; for (int k = 0; k < R.nci; k++) if (R.cim[k] == &im[id]) return 1; return 0; }
const vka_img *vka_tex_id_fb_image(int id) { return &im[id]; }
static void vka_rp_end(void);
'''
MAIN = r'''
static unsigned rnd_(void) { static unsigned r = 1; r = r * 1103515245u + 12345u; return r >> 16 & 0x7fff; }
static void vka_rp_end(void) { if (!R.on) return; rp_note_end(); R.on = 0; }
static void begin(p_set_rt rt) { R.on = 1; R.has_rt = 1; R.rt = rt; rp_note_begin(&rt, 1); }
int main(void) {
    vka_shader s = {0}; vka_shader *sh[VKA_NSTAGE] = {&s, &s, NULL}; unsigned seen[5] = {0};
    for (int t = 0; t < 200000; t++) {
#define RND(n) (rnd_() % (n))
        vka_dstate d = {RND(6) == 0}; memset(&g_wk, 0, sizeof g_wk); R.nci = (int)(RND(3)); R.wrote = RND(4) | (RND(2) ? VKPE_DEPTH : 0);
        for (int k = 0; k < R.nci; k++) { R.cim[k] = &im[1 + k]; R.cslot[k] = (uint8_t)k; }
        for (int st = 0; st < 2; st++) { g_wk.pool[st] = RND(12) == 0; g_wk.n[st] = RND(25) == 0 ? -1 : (int)(RND(4));
            for (int i = 0; i < g_wk.n[st]; i++) g_wk.r[st][i] = (vka_res){(int)(RND(3)), (int)(RND(7)), 0, RND(20) == 0}; }
        int h = bar_hazard(sh, &d), why = h ? bar_why(sh, &d) : 0;
        if (!h) { assert(!draw_writes(sh, &d)); continue; }
        assert(why >= VKPE_MEM && why <= VKPE_UNWRITTEN && (why == VKPE_MEM) == !!draw_writes(sh, &d)); seen[why]++;
        unsigned at = 0; int pool = 0;
        for (int st = 0; st < 2; st++) if (!(st == 1 && d.rast_discard)) { pool |= g_wk.pool[st] || g_wk.n[st] < 0;
            for (int i = 0; i < g_wk.n[st]; i++) if (g_wk.r[st][i].what != VKA_R_BUF && g_wk.r[st][i].tid) { int id = g_wk.r[st][i].tid; at |= id == 5 ? VKPE_DEPTH : id <= R.nci ? 1u << (id - 1) : 0; } }
        if (why != VKPE_MEM) { assert((why == VKPE_POOL) == pool); if (!pool) assert((why == VKPE_WRITTEN) == ((at & R.wrote) != 0)); }
    }
    for (int i = 1; i < 5; i++) assert(seen[i] > 100);
    p_set_rt a = {1, 2}, b = {3, 2};
    begin(a); vka_rp_end_why(VKPE_MESH); begin(a); assert(g_reopen[VKPE_MESH] == 1);
    vka_rp_end_why(VKPE_POOL); begin(b); assert(!g_reopen[VKPE_POOL]);                     // other targets
    vka_rp_end_why(VKPE_POOL); vka_n_sbar++; begin(b); assert(!g_reopen[VKPE_POOL]);       // a barrier between
    vka_rp_end_why(VKPE_POOL); ops++; begin(b); assert(!g_reopen[VKPE_POOL]);              // a copy or a clear between
    vka_rp_end(); begin(b); assert(g_reopen[VKPE_OTHER] == 1);                             // the reason before does not stay
    vka_rp_end(); vka_rp_end_why(VKPE_IMAGES); begin(b); assert(g_reopen[VKPE_OTHER] == 2 && !g_reopen[VKPE_IMAGES]);   // no pass was open: nothing ended for it
    return 0;
}
'''


def cut(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


class PassEndWhy(unittest.TestCase):
    def test_reasons(self):
        s = (VK / 'vka_draw.c').read_text()
        notes = cut(s, 'static struct { int why, has;', '// 3DECKER-NX end')
        writes = s[s.rindex('static int draw_writes(', 0, s.index('static int bar_hazard(')):s.index('static int bar_hazard(')]
        code = HEAD + notes + writes + cut(s, 'static int bar_hazard(', 'static int depth_sampled(') + MAIN
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 'why.c'
            c.write_text(code)
            subprocess.run(['gcc', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-sequence-point', '-fsanitize=address,undefined', '-I', str(VK), str(c), '-o', str(c.with_suffix(''))], check=True)
            subprocess.run([str(c.with_suffix(''))], check=True)


if __name__ == '__main__':
    unittest.main()
