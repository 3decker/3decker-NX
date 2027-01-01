"""A copy that fills the whole of a texture with no image yet (vka_tex.c over_whole, vka_exec.c copy_b2t / copy_t2t_over; DM_VK_COPY_OVER): its old content was uploaded from the storage and
written over at once. The three replays' own code, cut from their sources, runs over a model of images in plain memory: thousands of random copies (levels, layers, regions, formats, copies that
are left out) must leave the same texels with the switch on as with it off, with fewer uploads, and never a texel nobody wrote."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')

STUB = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int VkCommandBuffer;
typedef struct { int xoffset, yoffset, zoffset, width, height, depth; } NVNcopyRegion;
typedef struct { int width, height, depth, levels, samples, format, target; } desc_t;
typedef struct { uint64_t serial; uint8_t *mem; desc_t d; struct { size_t size; } L; } tex_t;
typedef struct { int set_levels, base_level, set_layers, min_layer, set_format, format; } view_t;
typedef struct { const tex_t *tex; int has_view; view_t view; NVNcopyRegion r; } p_copy_b2t;
typedef struct { const tex_t *src, *dst; int has_sv, has_dv; view_t sv, dv; NVNcopyRegion sr, dr; int flags; } p_copy_t2t;
enum { DM_COPY_RESOLVE = 256, NVN_COPY_FLAGS_MIRROR_X_BIT = 2, NVN_COPY_FLAGS_MIRROR_Y_BIT = 4, NVN_COPY_FLAGS_MIRROR_Z_BIT = 8, NVN_TEXTURE_TARGET_2D = 1, NVN_TEXTURE_TARGET_3D = 2, NVN_TEXTURE_TARGET_2D_ARRAY = 4 };
enum { ST_ZERO, ST_FILL, ST_TRACK };
typedef struct { int kind, bw; } vka_fmt;
typedef struct { uint64_t serial, stamp, hash, head, up_fence, tf_up, gw_seen; const uint8_t *mem; uint8_t *snap, *px; vka_fmt f; struct { int fam; } m;
    uint32_t w, h, depth, layers, levels, samples, base; int is_video, gl_ahb, vpool, soft, rs, rsc, half, track, gpu_owned; } vka_img;
typedef struct { vka_img *im; } smap_ent;
#define VLOG(...) ((void)0)
#define VKA_ENV(k, d) (env(k, d))
static int g_on = 1, vka_grid_enabled, g_ss_fill, block_candidate; static uint64_t g_tf_epoch, g_gw_over; struct { int mali_staging; } V;
static int env(const char *k, int d) { return !strcmp(k, "DM_VK_COPY_OVER") ? g_on && d : d; }
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static smap_ent g_map[8]; static smap_ent *map_get(uint64_t s) { return g_map[s].im ? &g_map[s] : NULL; }
static int vka_atlas_on(void) { return 0; } static int vka_rs_on(void) { return 0; } static int vka_nan_on(void) { return 0; } static int vka_grid_on(void) { return 0; }
static uint64_t nvn_dirty_now(void) { return 1; } static int g_protects; static void nvn_dirty_protect(const void *p, size_t n) { (void)p; (void)n; g_protects++; }
static uint64_t now_ns(void) { return 0; } static int compressed(const vka_fmt *f) { return f->bw > 1; }
static _Atomic uint64_t g_first_prot_ns, g_first_edge_ns; static int mip_moves; static int mip_restore(vka_img *i, int c) { (void)i; (void)c; return 0; } static void grid_source(vka_img *i, const tex_t *t, uint8_t *c, int o, int f) { (void)i; (void)t; (void)c; (void)o; (void)f; }
static void late_hash(vka_img *i, int d) { (void)i; (void)d; } static void first_read(void) {} static void img_edges_take(vka_img *i) { (void)i; } static __attribute__((unused)) void img_edges_forget(vka_img *i) { (void)i; } static uint64_t mem_hash(const void *p, size_t n) { (void)p; (void)n; return 0; }
static uint8_t *gw_content(const void *p, size_t n, uint64_t *s) { (void)p; (void)n; *s = 1; return NULL; } static uint8_t *unmapped_content(const tex_t *t) { (void)t; return NULL; }
static uint64_t vka_fence_last(void) { return 0; } static uint64_t vka_done(void) { return 0; } enum { M6C_SRC_RECONCILE };
static void mali_gw_sync_spans_locked(uint64_t d, uintptr_t a, uintptr_t b, int s, void *p, int x, int y) { (void)d; (void)a; (void)b; (void)s; (void)p; (void)x; (void)y; } static void vka_mali_auth_reconcile(uintptr_t a, size_t n) { (void)a; (void)n; }
static int vka_up_cur(int c) { return c; } static void vka_barrier(int c) { (void)c; }
static int g_uploads;
static void upload(vka_img *im, const tex_t *t, int cb) { (void)cb; g_uploads++; memcpy(im->px, t->mem, t->L.size); }   // (the model's image: one byte a texel, level after level, as the storage)
'''

MODEL = r'''
static int g_cb = 1, g_fail, g_first = ST_FILL;
static uint32_t lw(const desc_t *d, int l) { int v = d->width >> l; return v ? v : 1; }
static uint32_t lh(const desc_t *d, int l) { int v = d->height >> l; return v ? v : 1; }
static void img_first_use(vka_img *im, const tex_t *t, int cb, int mode) {
    if (mode == ST_ZERO) { memset(im->px, 0, t->L.size); return; }
    if (mode == ST_TRACK) { im->track = 1; upload_tracked(im, t, cb @F@); } else upload_fill(im, t, cb);
}
static vka_img *get(const tex_t *t) {
    if (g_map[t->serial].im) return g_map[t->serial].im;
    vka_img *im = calloc(1, sizeof *im); im->serial = t->serial; im->mem = t->mem; im->px = malloc(t->L.size); memset(im->px, 0xEE, t->L.size);   // 0xEE: undefined
    im->w = t->d.width; im->h = t->d.height; im->depth = t->d.target == NVN_TEXTURE_TARGET_3D ? t->d.depth : 1; im->layers = t->d.target == NVN_TEXTURE_TARGET_3D ? 1 : t->d.depth; im->levels = t->d.levels; im->samples = 1;
    im->f.kind = t->d.format == 9 ? 3 : 0; im->f.bw = 1; g_map[t->serial].im = im;
    int mode = g_first, ucb = 0, cb = g_cb;
@FIRST@
    return im;
}
static uint8_t *at(vka_img *im, const desc_t *d, int lv, int z) { size_t o = 0; for (int l = 0; l < lv; l++) o += (size_t)lw(d, l) * lh(d, l) * d->depth; return im->px + o + (size_t)z * lw(d, lv) * lh(d, lv); }
static void copy_bt(const p_copy_b2t *c, int to_tex) {
    assert(to_tex); vka_img *im = get(c->tex); if (g_fail) return;   // a source that is not placed, an aspect that is not copied
    int lv = c->has_view && c->view.set_levels ? c->view.base_level : 0, l0 = c->has_view && c->view.set_layers ? c->view.min_layer : 0, nz = c->r.depth > 0 ? c->r.depth : 1;
    for (int z = 0; z < nz && z < 64; z++) for (int y = 0; y < c->r.height; y++) memset(at(im, &c->tex->d, lv, l0 + c->r.zoffset + z) + (c->r.yoffset + y) * lw(&c->tex->d, lv) + c->r.xoffset, 0x40 + z + y, c->r.width);
    im->gpu_owned = 1; im->track = 0;
}
static int lim(int v, int n) { return v < n ? v : n - 1; }
static void copy_t2t(const p_copy_t2t *c) {
    vka_img *s = get(c->src), *d = get(c->dst); if (g_fail) return;
    int sl = c->has_sv && c->sv.set_levels ? c->sv.base_level : 0, dl = c->has_dv && c->dv.set_levels ? c->dv.base_level : 0, nz = c->sr.depth > 0 ? c->sr.depth : 1;
    if (c->src->d.target == NVN_TEXTURE_TARGET_3D || c->dst->d.target == NVN_TEXTURE_TARGET_3D) nz = 1;
    int w = c->dr.width, h = c->dr.height, sw = lw(&c->src->d, sl), sh = lh(&c->src->d, sl);
    if (w == c->sr.width && w > sw - c->sr.xoffset) w = sw - c->sr.xoffset; if (h == c->sr.height && h > sh - c->sr.yoffset) h = sh - c->sr.yoffset;   // (a plain copy is clamped to the source)
    if (w <= 0 || h <= 0 || c->sr.zoffset + nz > c->src->d.depth || c->dr.zoffset + nz > c->dst->d.depth) return;
    for (int z = 0; z < nz; z++) for (int y = 0; y < h; y++) for (int x = 0; x < w; x++)
        at(d, &c->dst->d, dl, c->dr.zoffset + z)[(c->dr.yoffset + y) * lw(&c->dst->d, dl) + c->dr.xoffset + x] = at(s, &c->src->d, sl, c->sr.zoffset + z)[lim(c->sr.yoffset + y * c->sr.height / c->dr.height, sh) * sw + lim(c->sr.xoffset + x * c->sr.width / c->dr.width, sw)];   // (a blit clamps)
    d->gpu_owned = 1; d->track = 0;
}
@WRAP@
static uint32_t g_r; static uint32_t rnd(uint32_t n) { g_r = g_r * 1664525u + 1013904223u; return (g_r >> 8) % n; }
static void tex(tex_t *t, uint64_t s, int plain) {
    static uint8_t mem[3][1 << 16]; t->serial = s; t->mem = mem[s]; t->d = (desc_t){4 << rnd(3), 4 << rnd(3), 1, plain || rnd(3) ? 1 : 3, 1, rnd(8) ? 1 : 9, NVN_TEXTURE_TARGET_2D};
    if (!rnd(3)) { t->d.target = rnd(2) ? NVN_TEXTURE_TARGET_3D : NVN_TEXTURE_TARGET_2D_ARRAY; t->d.depth = 2 + rnd(3); t->d.levels = 1; }
    t->L.size = 0; for (int l = 0; l < t->d.levels; l++) t->L.size += (size_t)lw(&t->d, l) * lh(&t->d, l) * t->d.depth;
    for (size_t i = 0; i < t->L.size; i++) t->mem[i] = 1 + rnd(50);
}
static NVNcopyRegion region(const desc_t *d, int lv) {   // mostly the whole level
    NVNcopyRegion r = {0, 0, 0, lw(d, lv), lh(d, lv), rnd(4) ? d->depth : 1};
    if (!rnd(5)) r.width--; if (!rnd(5)) r.height -= 2; if (!rnd(6)) { r.xoffset = 1; r.width--; } if (!rnd(6)) { r.yoffset = 1; r.height--; } if (d->depth > 1 && !rnd(5)) { r.zoffset = 1; r.depth = 1; } if (r.depth == 1 && rnd(2)) r.depth = 0;
    if (r.width < 1) { r.width = 1; r.xoffset = 0; } if (r.height < 1) { r.height = 1; r.yoffset = 0; }
    return r;
}
static int g_whole;
static size_t run(uint32_t seed, int on, uint8_t *out) {
    g_r = seed; g_on = on; g_uploads = 0; tex_t a, b; tex(&a, 1, 0); tex(&b, 2, 1); g_fail = !rnd(6); g_first = rnd(5) ? 1 + rnd(2) : ST_ZERO; g_whole = 0;
    if (rnd(2)) b.d.format = a.d.format;
    int lv = rnd(a.d.levels); view_t v = {.set_levels = lv > 0 || rnd(2), .base_level = lv};
    if (a.d.target == NVN_TEXTURE_TARGET_2D_ARRAY && !rnd(3)) { v.set_layers = 1; v.min_layer = 1; }
    if (rnd(2)) {
        p_copy_b2t c = {&a, lv || v.set_layers || rnd(2), v, region(&a.d, lv)};
        if (v.set_layers) { c.r.depth = 1; c.r.zoffset = 0; }
        g_whole = !g_fail && a.d.levels == 1 && c.r.width == a.d.width && c.r.height == a.d.height && (c.r.depth ? c.r.depth : 1) == a.d.depth && a.d.format != 9;
        copy_b2t(&c);
    } else {
        p_copy_t2t c = {&b, &a, 0, 1, {0}, v, {0}, region(&a.d, lv), 0}; c.sr = c.dr; c.sr.zoffset = 0; if (v.set_layers) { c.sr.depth = c.dr.depth = 1; c.dr.zoffset = 0; }
        if (!rnd(6)) c.sr.xoffset = 2; if (!rnd(6)) { c.sr.width = b.d.width; c.sr.height = b.d.height; } if (!rnd(8)) c.flags = DM_COPY_RESOLVE;
        copy_t2t_over(&c);
    }
    vka_img *im = g_map[1].im; memcpy(out, im->px, a.L.size); assert(!g_over.im && !g_over.t && !g_over_now);
    for (int i = 1; i < 3; i++) if (g_map[i].im) { free(g_map[i].im->px); free(g_map[i].im); g_map[i].im = NULL; }
    return a.L.size;
}
int main(void) {
    static uint8_t x[1 << 16], y[1 << 16]; long less = 0, whole = 0, back = 0;
    for (uint32_t s = 1; s < 200000; s++) {
        size_t n = run(s * 2654435761u, 0, x); int u0 = g_uploads; int first = g_first; size_t m = run(s * 2654435761u, 1, y); int u1 = g_uploads;
        if (n != m || memcmp(x, y, n)) { printf("FAIL: seed %u: other texels with the upload left out\n", s); return 1; }
        if (u1 > u0) { printf("FAIL: seed %u: %d uploads, %d before\n", s, u1, u0); return 1; }
        less += u0 - u1;
        if (g_whole && first != ST_ZERO) { whole++; if (u1) { printf("FAIL: seed %u: a buffer copy fills the new texture and its old content was uploaded\n", s); return 1; } }
    }
    back = (long)g_over_back; printf("over ok: %ld uploads left out, %ld whole buffer copies, %ld made after all\n", less, whole, back);
    return !(less > 1000 && whole > 1000 && back > 100);
}
'''


def upload_result(src, e):   # the Switch 2 engine's uploads say whether they were made, and its helpers can take a first one (upload_beside)
    if not e.startswith('s2'):
        return src
    src = src.replace('static void upload(', 'static int upload(').replace('memcpy(im->px, t->mem, t->L.size); }', 'memcpy(im->px, t->mem, t->L.size); return 1; }')
    return src.replace('} vka_img;', 'uint64_t up_rp; } vka_img;') + 'static uint64_t vka_rp_fence(void) { return 1; }\nstatic int g_reup_beside; static int upload_beside(vka_img *im, const tex_t *t, int cb) { return t->serial % 2 ? upload(im, t, cb) : 0; }\n'


def function(text, head):
    i = re.search('^' + re.escape(head) + r'.*\{', text, re.M).start()
    return text[i:text.index('\n}\n', i) + 3]


UNMAPPED = 'static uint8_t *unmapped_content(const tex_t *t) { (void)t; return NULL; }'
UNMAPPED_S2 = 'static int unmapped_content(const tex_t *t, uint8_t **c) { (void)t; *c = NULL; return 1; }'   # the Switch 2 engine's tells a copy it has no memory for apart


class CopyOver(unittest.TestCase):
    def test_same_texels_with_fewer_uploads(self):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            self.skipTest('no C compiler')
        for e in ENGINES:
            with self.subTest(e), tempfile.TemporaryDirectory() as d:
                tex = (ROOT / e / 'vka_tex.c').read_text(encoding='utf-8')
                ex = (ROOT / e / 'vka_exec.c').read_text(encoding='utf-8')
                i = tex.index('static _Thread_local struct { const tex_t *t; uint32_t lv, l0;')
                own = tex[i:tex.index('\n}\n', tex.index('static int over_skip(', i)) + 3] + ''.join(function(tex, h) for h in ('static void upload_tracked(', ('static int' if e.startswith('s2') else 'static void') + ' upload_fill(', 'void vka_tex_over_end('))
                i = tex.index('            g_over_now = ')
                first = tex[i:tex.index('g_over_now = 0;', i) + 15]
                self.assertIn('img_first_use(im, t, ucb ? ucb : cb, mode);', first)
                wrap = function(ex, 'static void copy_b2t(') + function(ex, 'static void copy_t2t_over(')
                when = 'g_cb && !S.copy_skip' if e.startswith('s2') else 'g_cb'
                self.assertIn(f'case OP_COPY_B2T: if ({when}) ' + ('copy_b2t(copy_taken(a, h.size));' if e.startswith('s2') else '{ p_copy_b2t r; vka_rec_take(&r, a, sizeof r); copy_b2t(&r); }'), ex)
                self.assertIn(f'case OP_COPY_T2T: if ({when}) {{ p_copy_t2t r; vka_rec_take(&r, a, sizeof r); copy_t2t_over(&r); }}', ex)
                src = upload_result(STUB if e.startswith('dm/') else STUB.replace(UNMAPPED, UNMAPPED_S2), e) + own + MODEL.replace('@FIRST@', first).replace('@WRAP@', wrap).replace('@F@', ', 1' if e.startswith('s2') else '')
                (Path(d) / 't.c').write_text(src, encoding='utf-8')
                exe = str(Path(d) / 't.exe')
                p = subprocess.run([cc, '-std=gnu11', '-O1', '-w', str(Path(d) / 't.c'), '-lpthread', '-o', exe], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr[-4000:])
                p = subprocess.run([exe], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, e + ': ' + p.stdout[-2000:] + p.stderr[-2000:])
                self.assertIn('over ok', p.stdout)
                print(e, p.stdout.strip())


if __name__ == '__main__':
    unittest.main()
