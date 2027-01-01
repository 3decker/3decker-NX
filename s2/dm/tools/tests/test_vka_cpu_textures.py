"""Which textures the replay takes from guest storage, with and without the tex_dirty_upload profile key."""
import unittest

from test_vka_texture_replay import run_fixture, section

FIXTURE = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "nvn.h"
typedef struct { uint32_t flags, target, samples, levels, width, height, depth, format, pkg_layout; } nvn_texdesc;
typedef struct { const uint8_t *mem; const void *pool; int has_layout; uint64_t serial; nvn_texdesc d; struct { uint64_t size; uint32_t tileH, tileD; } L; } tex_t;
typedef struct { unsigned bw, bh, bpb, kind; } vka_fmt;
typedef struct vka_img { const uint8_t *mem; int gpu_owned, refs, track, follow, gpr_in, live_ix, mode; uint64_t gpu_last, up_rp, serial; uint32_t w, h; struct { uint64_t size; } L; struct { uint32_t format; } d; } vka_img;
#define VKA_GPR_T vka_img
#include "vka_gpuranges.h"
static vka_gpr g_gpr;
enum { ST_ZERO, ST_FILL, ST_TRACK, ST_SPARSE };
enum { VKTL_PARK_ONCE_MAX = 1 << 20 };
#define LOG_ON(c) 0
#define VLOGQ(...) ((void)0)
#define VLOG(...) ((void)0)
static int first_use = 1, key, nvn2, data, flushed, gpu_over;
static unsigned pool_flags;
#define DM_GAME_TEX_DIRTY_UPLOAD key
static int env(const char *n, int d) { return strcmp(n, "DM_VK_STORAGE_FIRST_USE") || first_use < 0 ? d : first_use; }
#define VKA_ENV(n, d) env(n, d)
#define vka_nvn2() nvn2
#define compressed(f) ((f)->bw > 1)
#define sparse_sampled(t, f) 0
#define dm_codec_is_video_mem(...) 0
#define mem_any_mapped(c, t) data
#define nvn_flushed(...) flushed
#define nvn_dirty_span(m, n) ((const void *)(m))
static int nvn_pool_live(const void *p, unsigned *f, int *sp) { (void)p; if (f) *f = pool_flags; if (sp) *sp = 0; return 1; }
static uint8_t storage[4096];
static vka_img over = {.mem = storage, .gpu_owned = 1};
static vka_img *live_first(const uint8_t *m, int *k) { (void)m; (void)k; return gpu_over ? &over : NULL; }
static vka_img *live_next(vka_img *i, const uint8_t *m, int *k) { (void)i; (void)m; (void)k; return NULL; }
#define img_pool_dead(i) 0
""" + section("static int gpu_image_over(", "static uint64_t mem_hash(") + r"""
enum { UNCACHED = NVN_MEMORY_POOL_FLAGS_CPU_UNCACHED, CACHED = NVN_MEMORY_POOL_FLAGS_CPU_CACHED, NOACCESS = NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS };
static int mode(int comp, int sampled, unsigned flags) {
    tex_t t = {.mem = storage, .pool = storage, .serial = 1, .d = {.flags = flags, .target = NVN_TEXTURE_TARGET_2D, .samples = 1, .levels = 1, .width = 32, .height = 32}, .L = {.size = 4096}};
    vka_fmt f = {comp ? 4 : 1, comp ? 4 : 1, comp ? 16 : 4, 0};
    return storage_mode(&t, storage, &f, 0, sampled);
}
int main(int argc, char **argv) {
    nvn2 = atoi(argv[1]); assert(argc == 2);
    static const unsigned pools[] = {UNCACHED, CACHED, NOACCESS};
    static const unsigned blocked[] = {NVN_TEXTURE_FLAGS_COMPRESSIBLE, NVN_TEXTURE_FLAGS_COMPRESSIBLE | NVN_TEXTURE_FLAGS_IMAGE};
    for (int p = 0; p < 3; p++) for (int bits = 0; bits < 16; bits++) {
        pool_flags = pools[p]; data = bits & 1; flushed = bits >> 1 & 1; gpu_over = bits >> 2 & 1; int comp = bits >> 3;
        key = 0; int off = mode(comp, 1, 0);
        // What the GPU drew over the same storage stays; a pool the CPU cannot write is never followed
        if (pool_flags == NOACCESS) assert(off != ST_TRACK);
        if (gpu_over && !(comp && data)) assert(off != ST_TRACK);
        // The CPU can fill it now or later: followed with no profile key
        if (pool_flags != NOACCESS && !gpu_over && (comp || pool_flags == UNCACHED || flushed || nvn2)) assert(off == ST_TRACK);
        // The key only decides one case any more: a Switch 1 uncompressed texture in a cached pool that nothing flushed
        key = 1; int on = mode(comp, 1, 0); key = 0;
        int open = !nvn2 && !comp && pool_flags == CACHED && !flushed && !gpu_over;
        assert((on != off) == open);
        // DM_VK_STORAGE_FIRST_USE=2 decides that case as the key does, but ends the following at a draw, and changes no other
        first_use = 2; int all = mode(comp, 1, 0); assert(all == on && (!open || g_follow)); assert(mode(comp, 0, 0) == (first_use = 1, mode(comp, 0, 0)));
        first_use = -1; assert(mode(comp, 1, 0) == all); first_use = 1;   // with nothing set, every game gets that
        // A render target, copy destination or shader image first: decided as before
        int first = mode(comp, 0, 0);
        assert(first == (comp && data && pool_flags != NOACCESS ? ST_TRACK :
                         data && (comp || pool_flags != CACHED || flushed) ? ST_FILL : ST_ZERO));
        for (int i = 0; i < 2; i++) assert(mode(comp, 1, blocked[i]) != ST_TRACK);
        // IMAGE permits a store, which a first read does not make: storage the CPU still fills is followed from it, until the GPU writes there
        int coherent = pool_flags == UNCACHED || (pool_flags == CACHED && nvn2), image = mode(comp, 1, NVN_TEXTURE_FLAGS_IMAGE);
        if (coherent && !gpu_over) assert(image == ST_TRACK && g_follow); else assert(image != ST_TRACK);
        assert(mode(comp, 0, NVN_TEXTURE_FLAGS_IMAGE) != ST_TRACK);
        assert(mode(comp, 1, NVN_TEXTURE_FLAGS_SPARSE) == off);   // the flag alone, in an ordinary pool, says nothing (test_vka_sparse_flag.py)
    }
    // An evicted render target made again over empty storage has lost its content, tracked or not: the eviction rule must still learn from it
    pool_flags = UNCACHED; flushed = gpu_over = 0; tex_t t = {.mem = storage};
    data = 0; assert(mode(0, 1, 0) == ST_TRACK && starts_empty(&t, ST_TRACK) && starts_empty(&t, ST_ZERO));
    data = 1; assert(mode(0, 1, 0) == ST_TRACK && !starts_empty(&t, ST_TRACK) && !starts_empty(&t, ST_FILL));
    // A drawn image that only overlaps the storage, from before its start or inside it, keeps a new texture from following; one that ends where it starts, or was finalized, does not
    static uint8_t mem[3 * 4096]; data = 1;
    vka_img big = {.mem = mem, .gpu_owned = 1, .refs = 1, .gpu_last = 5, .L = {4097}}, in = {.mem = mem + 6000, .gpu_owned = 1, .refs = 1, .gpu_last = 9, .L = {16}};
    gpr_add(&g_gpr, &in); gpr_add(&g_gpr, &big); gpr_add(&g_gpr, &big); assert(g_gpr.n == 2 && g_gpr.v[0] == &big);
    assert(gpu_drawn_over(mem + 4096, 4096, NULL) == 9 && gpu_drawn_over(mem + 4096, 100, NULL) == 5 && gpu_drawn_over(mem + 4097, 100, NULL) == 0);
    in.refs = 0; assert(gpu_drawn_over(mem + 4096, 4096, NULL) == 5); in.refs = 1;
    tex_t o = {.mem = mem + 4096, .pool = mem, .serial = 2, .d = {.target = NVN_TEXTURE_TARGET_2D, .samples = 1, .levels = 1}, .L = {.size = 4096}}; vka_fmt f = {1, 1, 4, 0};
    if (!nvn2) assert(storage_mode(&o, o.mem, &f, 0, 1) != ST_TRACK && !g_follow);
    // Followed since before a draw over its storage: the CPU's next write there is not uploaded and the following ends. Its own draws, older ones and the key's textures do not end it
    vka_img im = {.mem = mem + 4096, .refs = 1, .track = 1, .follow = 1, .mode = ST_TRACK, .up_rp = 10, .L = {4096}};
    assert(!follow_ends(&im)); in.gpu_last = 10;
    im.follow = 0; assert(!follow_ends(&im) && im.track); im.follow = 1;
    assert(follow_ends(&im) && !im.track && im.mode == ST_FILL);
    gpr_del(&g_gpr, &big); gpr_del(&g_gpr, &big); gpr_del(&g_gpr, &in); assert(!g_gpr.n);
    assert(storage_mode(&o, o.mem, &f, 0, 1) == ST_TRACK && g_follow == !nvn2);
    // =2: a drawn target that only overlaps the storage still keeps a texture in a cached pool from following
    if (!nvn2) { first_use = 2; pool_flags = CACHED; flushed = 0; over = (vka_img){.mem = o.mem, .gpu_owned = 1, .refs = 1, .gpu_last = 3, .L = {16}};
        assert(storage_mode(&o, o.mem, &f, 0, 1) == ST_TRACK && g_follow); gpr_add(&g_gpr, &over); assert(storage_mode(&o, o.mem, &f, 0, 1) != ST_TRACK); }
    first_use = 0; pool_flags = UNCACHED; data = flushed = gpu_over = 0;   // the switch turns the rule off
    assert(mode(1, 1, 0) == ST_ZERO); free(g_gpr.v);
}
"""

FLUSH = r"""
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "nvn.h"
typedef struct vka_img { const uint8_t *mem; struct { uint64_t size; } L; struct { uint32_t flags, format; } d; struct { int kind; } f; uint64_t serial; uint32_t w, h; int samples;
    int track, follow, gpu_owned, cpu_dirty, vpool, wt, is_video, inited, over, dead; struct vka_img *par; } vka_img;
#define VLOGQ(...) ((void)0)
static int on = 1;
#define VKA_ENV(n, d) on
#define img_pool_dead(i) (i)->dead
#define gpu_drawn_over(m, n, i) (i)->over
#define nvn_dirty_span(m, n) 1
static vka_img *g_live[8]; static int g_nlive; static uint64_t g_live_gen;
""" + section("static int img_by_mem(", "static int gw_room(void) {") + section("static uint64_t *g_redo", "void mtl_tex_cpu_written(") + r"""
static uint8_t m[0x10000];
static void add(vka_img *i) { i->serial = (uint64_t)g_nlive + 1; i->inited = i->samples = 1; g_live[g_nlive++] = i; g_live_gen++; }
static int took(uint64_t off, uint64_t n) { g_nredo = 0; vka_tex_flushed(m + off, n); flush_drain_locked();
    for (int i = 0; i < g_nredo; i++) for (int j = 0; j < g_nlive; j++) if (g_live[j]->serial == g_redo[i]) g_live[j]->cpu_dirty = 0;   // (as the prepare's upload does)
    return g_nredo; }
int main(void) {
    vka_img c = {.mem = m + 0x3000, .L = {0x1000}}, big = {.mem = m, .L = {0x8000}}, b = {.mem = m + 0x2000, .L = {0x1000}}, a = {.mem = m + 0x1000, .L = {0x1000}};
    add(&c); add(&b); add(&a);
    assert(took(0x2000, 0x1000) == 1 && g_redo[0] == b.serial && b.follow && !a.follow && !c.follow);   // the neighbours that only touch the range are left
    assert(took(0x2fff, 2) == 2 && took(0x9000, 16) == 0);
    add(&big); assert(took(0x7000, 16) == 1 && g_redo[0] == big.serial);   // it starts before all the others and still reaches the range
    big.dead = 1;
    // What the GPU made, or drew over, or what is followed already stays as it is
    int *no[] = {&b.gpu_owned, &b.over, &b.track, &b.cpu_dirty, &b.vpool, &b.wt, &b.is_video, &b.dead};
    for (unsigned i = 0; i < sizeof no / sizeof *no; i++) { *no[i] = 1; assert(!took(0x2000, 0x1000)); *no[i] = 0; assert(took(0x2000, 0x1000) == 1); }
    b.par = &a; assert(!took(0x2000, 0x1000)); b.par = NULL; b.inited = 0; assert(!took(0x2000, 0x1000)); b.inited = 1; b.d.flags = NVN_TEXTURE_FLAGS_COMPRESSIBLE; assert(!took(0x2000, 0x1000)); b.d.flags = 0;
    // Asked when the submission is prepared: a draw recorded after the flush counts
    g_nredo = 0; vka_tex_flushed(b.mem, 16); b.gpu_owned = 1; flush_drain_locked(); assert(!g_nredo); b.gpu_owned = 0;
    vka_tex_flushed(b.mem, 16); vka_tex_flushed(c.mem, 16); vka_tex_flushed(b.mem + 64, 16); flush_drain_locked(); assert(g_nredo == 2); b.cpu_dirty = c.cpu_dirty = g_nredo = 0;   // once per submission
    // Pieces one after the other are one range; an image freed since is not looked at
    vka_tex_flushed(b.mem, 16); vka_tex_flushed(b.mem + 16, 16); assert(g_nflr == 1); vka_tex_flushed(c.mem + 64, 16); assert(g_nflr == 2);
    g_live[1] = g_live[--g_nlive]; g_live_gen++; flush_drain_locked(); assert(g_nredo == 1 && g_redo[0] == c.serial && !g_nflr);
    on = 0; assert(!took(0x1000, 0x1000) && !g_nflr);
}
"""


class CpuTextures(unittest.TestCase):
    def test_storage_the_cpu_writes_is_followed_without_a_profile_key(self):
        run_fixture("#include <stdlib.h>\n" + FIXTURE, args=(("0",), ("1",)))

    def test_a_texture_the_game_flushes_after_its_first_use_is_followed(self):
        run_fixture(FLUSH)


if __name__ == "__main__":
    unittest.main()
