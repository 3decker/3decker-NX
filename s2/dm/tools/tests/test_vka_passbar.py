"""The barrier after a draw pass and the draws that end one (vka_draw.c), run with stand-ins for the driver: which passes get a full, a scoped or a fragment-only barrier
(DM_VK_BAR_SCOPED, DM_VK_BAR_PASS_DST), which draws need the rest of the last one first, and what ends a pass after a game barrier taken inside it."""
from pathlib import Path
import tempfile
import unittest
import subprocess
import hostcc  # the POSIX calls a Windows C library lacks

GFX = Path(__file__).resolve().parents[2] / 'gfx'
VK = GFX / 'vk_android'

HEAD = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include "vka_passbar.h"
#define DMSH_VK_BF_RW 1
#define VKA_NSTAGE 8
enum {VKA_R_BUF, VKA_R_TEX, VKA_R_IMG, VKA_R_GMEM_LOG};
typedef uint64_t VkImage; typedef int VkCommandBuffer;
#define VK_NULL_HANDLE 0
typedef struct vka_img {VkImage img; struct vka_img *par; uint32_t pass_debt;} vka_img;
typedef struct {int gs_fx;} vka_shader;
typedef struct {int rast_discard; struct {int dt, dw, st;} ds; int st_wmask[2]; unsigned colors;} vka_dstate;
enum {VK_FORMAT_UNDEFINED};
static unsigned draw_colors(vka_shader *const sh[VKA_NSTAGE], const vka_dstate *d) { (void)sh; return d->rast_discard ? 0 : d->colors; }
typedef struct {int what, tid; uint8_t dim, flags;} vka_res;
static struct {int n[VKA_NSTAGE], pool[VKA_NSTAGE]; vka_res r[VKA_NSTAGE][8];} g_wk;
static struct {vka_img *target[9]; unsigned wrote, swrote, smp, held, block_mask; int on, swrite, capture, nbc, df, sf, rtu, owed, dread, rt_cont, bar_pending; int rt;} R;
static struct {int n;} UB;
static int dread_keep, unwritten, rtu_on, scoped, dst, rc_gpu, nan_on, vka_gp_active, g_cb = 1, full, ended, ended_dst, ended_depth, ended_mem, known = 1;
static _Atomic int vka_disp_pend;
static uint32_t debt; static void *g_iw; static int ready[8];   // ready: this slot's image is made and no target of the open pass (vka_slot_ready)
#define VKA_SLOT(st, i) ((st) * 8 + (i))
static int vka_slot_ready(int at, int tid, uint8_t dim) { (void)at; (void)dim; return ready[tid]; }
static int env_(const char *n, int d) { return !strcmp(n, "DM_VK_BAR_SCOPED") ? scoped : !strcmp(n, "DM_VK_BAR_PASS_DST") ? dst : !strcmp(n, "DM_VK_BAR_UNWRITTEN") ? unwritten : !strcmp(n, "DM_VK_DREAD_KEEP") ? dread_keep : d; }
#define VKA_ENV(n, d) env_(n, d)
static int vka_nan_on(void) { return nan_on; }
static void vka_barrier(int cb) { (void)cb; full++; }
static void vka_gp_mark(int cb, const char *f, int l) { (void)cb; (void)f; (void)l; }
static void vka_xp_ts(int cb, int s) { (void)cb; (void)s; }
static int vka_gbar_pass_end(int cb, int to, int depth, int mem) { (void)cb; if (!known) return 0; ended++; ended_dst = to && !mem; ended_depth = depth; ended_mem = mem; debt = ended_dst ? 7 : 0; return 1; }
static uint32_t vka_gbar_debt(void) { return debt; }
static vka_img im[8];   // texture ID i is im[i]; 0 and 7: none
static VkImage vka_tex_id_image_rec(int id, uint8_t dim) { (void)dim; return id > 0 && id < 7 ? im[id].img : 0; }
static int vka_tex_id_in_pass_rec(int id, uint8_t dim) { (void)dim; for (int k = 0; k < 9; k++) if (R.target[k] && id < 7 && R.target[k]->img == im[id].img) return k == 8 ? 2 : 1; return 0; }
'''
AGAIN = r'''
// The checks of draw_body before a draw, with the code after its pass is open: 0 the pass stayed open, else what ended it
static uint64_t g_bar_spared, g_bar_late, g_bar_why[4], g_rt_spared; static vkpb_as g_as; static int why_ended;
enum { PW_DSAMPLE, PW_DWRITE, PW_DKEPT, PW_N }; static uint64_t g_pw[PW_N];
static int rt_same(int a, int ha, const int *b, int hb) { (void)a; (void)ha; (void)b; (void)hb; return 1; }
static void vka_rp_end_why(int why) { why_ended = why ? why : -1; R.on = R.swrite = R.owed = R.dread = R.rt_cont = R.bar_pending = 0; R.wrote = R.swrote = R.smp = R.held = 0; }
static void rp_end_owed(void); static void bind(int st, int what, int tid, int flags);
static int draw(vka_shader *const sh[VKA_NSTAGE], const vka_dstate *d) {
    const int rt = 0, has_rt = 1; enum { R_has_rt = 1 }; why_ended = 0;
//CHECKS
    if (!R.on && g_as.on) { R.dread = g_as.dread; R.rt_cont = g_as.cont; R.bar_pending = g_as.pend; R.swrote = g_as.wrote; }   // rp_note_begin
    g_as.on = 0; R.on = 1; R.rtu = rtu_on;
    if ((R.df || R.sf) && !R.dread && depth_sampled(sh, d)) R.dread = 1;
//AFTER
    if (draw_writes(sh, d)) R.swrite = 1;
    return why_ended;
}
static void set_again(vka_shader *const sh[VKA_NSTAGE]) {
    enum { NONE = 3 };   // texture 1 is colour 0, 2 the depth, 3 no target
    vka_dstate col = {.colors = 1}, dep = {.colors = 1, .ds = {1, 1, 0}}, none = {0}; R.target[1] = NULL;
    #define NEW() do { vka_rp_end_why(1); g_as.on = 0; g_rt_spared = 0; } while (0)
    #define SMP(t) bind(1, VKA_R_TEX, t, 0)
    for (rtu_on = 0; rtu_on < 2; rtu_on++) {
        NEW(); SMP(NONE); draw(sh, &col);                                                       // the depth is only tested against
        for (int k = 0; k < 3; k++) { R.rt_cont = 1; SMP(2); assert(draw(sh, &col) == (rtu_on ? 0 : VKPB_E_DSAMP)); }
        assert(g_rt_spared == (rtu_on ? 3 : 0));
        NEW(); SMP(NONE); draw(sh, &dep); R.rt_cont = 1; SMP(2); assert(draw(sh, &col) == VKPB_E_DSAMP);   // the pass drew the depth: it must end
        NEW(); bind(1, VKA_R_BUF, 0, DMSH_VK_BF_RW); draw(sh, &col); R.rt_cont = 1; SMP(2); assert(draw(sh, &col) == VKPB_E_DSAMP);   // it wrote memory
        NEW(); R.block_mask = 1; SMP(NONE); draw(sh, &col); R.rt_cont = 1; SMP(2); assert(draw(sh, &col) == VKPB_E_DSAMP); R.block_mask = 0;
        NEW(); SMP(1); draw(sh, &none); R.rt_cont = 1; SMP(2); assert(draw(sh, &col) == VKPB_E_DSAMP);     // it writes a target sampled before
        NEW(); SMP(2); draw(sh, &col); assert(draw(sh, &dep) == VKPB_E_DWRITE);                 // depth sampled, then written
    }
    rtu_on = 1;   // what the end left out would have shown later draws ends the pass at the first that needs it
    #define LEFT() do { NEW(); SMP(NONE); draw(sh, &col); R.rt_cont = 1; SMP(2); assert(!draw(sh, &none) && R.owed); } while (0)
    LEFT(); SMP(1); assert(draw(sh, &none) == VKPB_E_OWED && R.dread && !R.owed);               // colour drawn before it (and the checks go on as if it had come: dread)
    LEFT(); bind(1, VKA_R_BUF, 0, DMSH_VK_BF_RW); assert(draw(sh, &none) == VKPB_E_OWED);
    LEFT(); memset(&g_wk, 0, sizeof g_wk); g_wk.pool[1] = 1; assert(draw(sh, &none) == VKPB_E_OWED);
    LEFT(); SMP(NONE); assert(!draw(sh, &col));
    NEW(); SMP(1); draw(sh, &none); R.rt_cont = 1; SMP(2); assert(!draw(sh, &none)); SMP(NONE); assert(draw(sh, &col) == VKPB_E_OWED);   // written after a sample before it
    dread_keep = 1;   // the default: a depth write goes on in the pass that sampled it, not once the targets were set again
    NEW(); SMP(2); draw(sh, &col); assert(!draw(sh, &dep)); R.rt_cont = 1; assert(draw(sh, &dep));
    dread_keep = 0;
}
'''
MAIN = r'''
static void pass(void) { full = ended = ended_dst = 0; debt = 0; for (int i = 0; i < 8; i++) im[i].pass_debt = 0; rp_end_barrier(rc_gpu); }
static void bind(int st, int what, int tid, int flags) { memset(&g_wk, 0, sizeof g_wk); g_wk.n[st] = 1; g_wk.r[st][0] = (vka_res){what, tid, 1, (uint8_t)flags}; }
int main(void) {
    for (int i = 0; i < 8; i++) im[i].img = 100 + (uint64_t)i;
    R.target[0] = &im[1]; R.target[8] = &im[2]; R.df = 1;
    // The barrier after the pass
    pass(); assert(full == 1 && !ended);                                       // as it was
    scoped = 1; pass(); assert(!full && ended == 1 && !ended_dst && ended_depth && !ended_mem && !im[1].pass_debt);
    R.swrite = 1; pass(); assert(!full && ended_mem); R.swrite = 0;
    for (int i = 0; i < 4; i++) {                                              // work the pass's own scope does not hold
        int *w[] = {&R.capture, &nan_on, &rc_gpu, (int *)&vka_disp_pend}; *w[i] = 1; dst = 1; pass(); assert(full == 1 && !ended); *w[i] = 0; dst = 0;
    }
    g_iw = &im; dst = 1; pass(); assert(full == 1 && !ended); g_iw = NULL; dst = 0;   // indirect draws watched: their buffers are copied right after
    known = 0; pass(); assert(full == 1); known = 1;
    scoped = 0; dst = 1; pass(); assert(!full && ended_dst && im[1].pass_debt == 7 && im[2].pass_debt == 7 && !im[3].pass_debt);
    R.swrite = 1; pass(); assert(!full && !ended_dst && !im[1].pass_debt); R.swrite = 0;
    R.block_mask = 1; pass(); assert(!ended_dst); R.block_mask = 0; R.nbc = 1; pass(); assert(!ended_dst); R.nbc = 0; UB.n = 1; pass(); assert(!ended_dst); UB.n = 0;
    im[1].par = &im[4]; pass(); assert(im[4].pass_debt == 7); im[1].par = NULL;

    // What a later draw needs of it: im[1], im[2] are owed
    pass();
    vka_shader s = {0}, gs = {0}; vka_shader *sh[VKA_NSTAGE] = {&s, &s, &gs, &s, &s, 0, &s, &s}; vka_dstate d = {0};
    bind(1, VKA_R_TEX, 1, 0); assert(!pass_debt_need(sh, &d));                 // the pixel shader's sample is covered
    static const int early[] = {0, 2, 3, 4, 6, 7};
    for (int k = 0; k < 6; k++) {
        int st = early[k];
        bind(st, VKA_R_TEX, 1, 0); assert(pass_debt_need(sh, &d));
        bind(st, VKA_R_TEX, 2, 0); assert(pass_debt_need(sh, &d));
        bind(st, VKA_R_TEX, 3, 0); assert(!pass_debt_need(sh, &d));            // a texture no such pass drew into
        bind(st, VKA_R_TEX, 7, 0); assert(pass_debt_need(sh, &d));             // no image known
        bind(st, VKA_R_IMG, 3, 0); assert(pass_debt_need(sh, &d));
        bind(st, VKA_R_BUF, 0, DMSH_VK_BF_RW); assert(pass_debt_need(sh, &d));
        bind(st, VKA_R_BUF, 0, 0); assert(!pass_debt_need(sh, &d));
        bind(st, VKA_R_GMEM_LOG, 0, 0); assert(pass_debt_need(sh, &d));
        memset(&g_wk, 0, sizeof g_wk); g_wk.pool[st] = 1; assert(pass_debt_need(sh, &d));
        memset(&g_wk, 0, sizeof g_wk); g_wk.n[st] = -1; assert(pass_debt_need(sh, &d));
    }
    memset(&g_wk, 0, sizeof g_wk); gs.gs_fx = 1; assert(pass_debt_need(sh, &d)); gs.gs_fx = 0;
    im[5].par = &im[1]; bind(0, VKA_R_TEX, 5, 0); assert(pass_debt_need(sh, &d));
    debt = 0; bind(0, VKA_R_TEX, 1, 0); assert(!pass_debt_need(sh, &d));

    // What ends the pass after a game barrier taken inside it
    R.wrote = 1;
    bind(1, VKA_R_BUF, 0, DMSH_VK_BF_RW); assert(bar_hazard(sh, &d, R.wrote) == 1);
    memset(&g_wk, 0, sizeof g_wk); g_wk.pool[1] = 1; assert(bar_hazard(sh, &d, R.wrote) == 2);
    bind(1, VKA_R_TEX, 1, 0); assert(bar_hazard(sh, &d, R.wrote) == 3);
    ready[3] = 1; bind(1, VKA_R_TEX, 3, 0); assert(!bar_hazard(sh, &d, R.wrote)); ready[3] = 0;
    bind(1, VKA_R_TEX, 2, 0); assert(bar_hazard(sh, &d, R.wrote) == 4);
    R.wrote |= VKPB_DEPTH; assert(bar_hazard(sh, &d, R.wrote) == 3); R.wrote = 1;
    bind(1, VKA_R_TEX, 2, 0); g_wk.n[1] = 2; g_wk.r[1][1] = (vka_res){VKA_R_TEX, 1, 1, 0}; assert(bar_hazard(sh, &d, R.wrote) == 3);
    R.target[1] = &im[6]; im[6].img = im[2].img; R.wrote = 2; bind(1, VKA_R_TEX, 2, 0); assert(bar_hazard(sh, &d, R.wrote) == 3); R.wrote = 1;   // the same image at another slot
    bind(1, VKA_R_TEX, 3, 0); assert(!bar_hazard(sh, &d, R.wrote));
    bind(1, VKA_R_TEX, 1, 0); d.rast_discard = 1; assert(!bar_hazard(sh, &d, R.wrote)); d.rast_discard = 0;
    set_again(sh);
    return 0;
}
'''


class PassBarrier(unittest.TestCase):
    def test_barrier_after_a_pass_and_what_ends_one(self):
        s = (VK / 'vka_draw.c').read_text(encoding='utf-8')
        tex = (VK / 'vka_tex.c').read_text(encoding='utf-8')

        def function(text, start):
            pos = text.index(start)
            return text[pos:text.index('\n}\n', pos) + 3]

        code = HEAD + 'static vka_img *id_image_rec(int id, uint8_t dim) { (void)dim; return id > 0 && id < 7 ? &im[id] : NULL; }\n'
        code += function(tex, 'int vka_tex_id_in_debt(')
        for start in ('static void rp_end_barrier(int copied) {', 'static int draw_writes(', 'static int bar_hazard(', 'static int pass_debt_need(vka_shader *const sh[VKA_NSTAGE], const vka_dstate *d) {'):
            code += function(s, start)
        for start in ('static unsigned pass_sampled(', 'static unsigned pass_writes(', 'static int depth_sampled('):
            code += function(s, start)
        a = s.index('    if (R.on && R.bar_pending) {')
        checks = s[a:s.index('\n', s.index('rp_end_owed();', a)) + 1]
        checks = '\n'.join(l for l in checks.split('\n') if 'ub_hazard(' not in l).replace('R.has_rt', 'R_has_rt')
        a = s.index('    if (R.rtu) R.smp |= pass_sampled(sh, d);')
        code += AGAIN.replace('//CHECKS', checks).replace('//AFTER', s[a:s.index('    if (!R.swrite', a)]) + function(s, 'static void rp_end_owed(void) {')
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / 'passbar.c'
            src.write_text(code + MAIN, encoding='utf-8', newline='')
            exe = src.with_suffix('')
            hostcc.run(['cc', '-std=gnu11', '-fsanitize=address,undefined', '-I', VK, src, '-o', exe], check=True)
            subprocess.run([str(exe)], check=True, timeout=60)

    def test_a_pass_knows_what_wrote_its_targets(self):
        s = (VK / 'vka_draw.c').read_text(encoding='utf-8')
        self.assertIn('unsigned pw = pass_writes(sh, d); R.wrote |= pw; R.swrote |= pw;', s)
        self.assertEqual(s.count('R.wrote |= ci >= 0 ? 1u << ci : VKPB_DEPTH;'), 3, 'a clear at the begin of a pass, one just after it, one inside it')


if __name__ == '__main__':
    unittest.main()
