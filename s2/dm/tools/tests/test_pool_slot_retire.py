"""The texture pool's slots when an image goes (Switch 2 engine): the engine's own code (vka_tex.c, cut out) with a GPU that lags behind. No slot may hold a view that is
destroyed: a shader reads any slot of the pool by a handle from memory, and the host cannot see which. The images kept for a few frames past their release (zombies) and the
put-off slot writes are the engine's too: an image is still read through its slot in those frames."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

VKA = Path(os.environ.get('SLOT_RETIRE_SRC') or Path(__file__).resolve().parents[2] / 'gfx/vk_android')
PRELUDE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_POOL_SLOT_RETIRE") ? RETIRE : (d))
#define VLOG(...) ((void)0)
#define VLOGQ(...) ((void)0)
static int reds, no_list, listed;
#define VRED_ONCE(...) (reds++)
static void *list_realloc(void *p, size_t n) { if (no_list) return NULL; listed++; return realloc(p, n); }   // no_list: no memory for the list of slots to clear
#define NVN_TEXTURE_FLAGS_IMAGE 0
typedef uint64_t VkImageView, VkSampler, VkDescriptorSet, VkCommandBuffer, VkImage; typedef int VkFormat, vka_imem;
enum { VK_NULL_HANDLE = 0, VK_FORMAT_UNDEFINED = 0, VK_IMAGE_LAYOUT_GENERAL = 1, VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,
       VK_IMAGE_USAGE_STORAGE_BIT = 8 };
typedef struct { VkSampler sampler; VkImageView imageView; int imageLayout; } VkDescriptorImageInfo;
typedef struct { int sType; const void *pNext; VkDescriptorSet dstSet; uint32_t dstBinding, dstArrayElement, descriptorCount; int descriptorType; const VkDescriptorImageInfo *pImageInfo; } VkWriteDescriptorSet;
typedef struct pool_s { uint64_t gen; } pool_t;
typedef struct { int flags, target, format, width, height, depth, levels; } nvn_texdesc;
typedef struct { uint64_t serial; void *mem; pool_t *pool; nvn_texdesc d; } tex_t;
typedef struct { int set_target, target, set_format, format; } view_t;
typedef struct { tex_t t; view_t v; uint8_t has_v, img; uint64_t pgen; } treg_ent;
struct vka_mem { uint64_t size; int z; };
typedef struct vka_img { int refs, holds, nkids, rc_reason, rc_repeat, gpu_owned, usage, track, pdead, soft, is_video, mode, w, h, fl; uint8_t pool_named, store_named; uint64_t swap_fence, serial, last_fence, first_fence, last_frame, bytes, atlas_bytes, ahead_frame, soft_saved; void *mem, *views; const void *pool; nvn_texdesc d;
    struct vka_img *par, *zold, *hnext; uint64_t hfence; uint32_t smap_n, slots, kheld; VkImage img; struct vka_mem m; int cflags, nvf, vf[2]; } vka_img;
#define VKA_SMAP_IM vka_img
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
#include "vka_smap.h"
#include "vka_poolslot.h"
enum { NV = 1 << 20, N = 400, MAXID = 1 << 20 };
static vksm g_smap, g_nomem; static vka_img *g_live[4096], *g_big[64], *g_lrz_prev; static int g_nlive, g_nbig, g_park_ok, g_soft_n; static uint64_t g_img_bytes, g_soft_bytes;
static struct { int driver_id, scoped_map, descriptor_join, dev, null_desc; } V = {.null_desc = NULLD}; enum { VK_DRIVER_ID_QUALCOMM_PROPRIETARY = 8, VK_DRIVER_ID_ARM_PROPRIETARY = 1, VK_DRIVER_ID_MESA_RADV, VK_DRIVER_ID_SAMSUNG_PROPRIETARY };
static _Atomic uint64_t g_tgen; static _Atomic uint32_t *g_tver; static VkDescriptorSet g_set = 1;
static uint32_t g_ntex_slots = N, g_nimg_slots = N; static uint8_t *g_pfb_st; static uint64_t g_pfb_made, g_pfb_made_b, g_pfb_again; enum { PFB_WANT = 1, PFB_NULL = 2, PFB_MADE = 4 }; enum { RC_AGE };
enum { ZERO = 1, DMSH_VK_DIM_ARRAY = 16, DMSH_VK_DIM_UINT = 32, DMSH_VK_DIM_SINT = 64, NVN_TEXTURE_TARGET_3D = 100, NVN_TEXTURE_TARGET_CUBEMAP, NVN_TEXTURE_TARGET_CUBEMAP_ARRAY, NVN_TEXTURE_TARGET_2D_ARRAY, NVN_TEXTURE_TARGET_BUFFER };
static treg_ent *g_treg; static int g_ntreg = N; static int g_slots_incomplete;
static uint64_t vka_n_ahead, g_ahead_b, g_atlas_lim; static int vktl_atlas_room(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
static int tex_ahead(int id, const treg_ent *e) { (void)id; (void)e; return 0; } static void tex_ahead_begin(void) {}
typedef struct { int kind, view; } vka_fmt; static int vka_fmt_of(int f, vka_fmt *o) { (void)f; o->kind = 0; return 1; }
static int no_ph; static VkImageView vka_placeholder_made(uint8_t dim) { (void)dim; return no_ph ? 0 : ZERO; }   // the 1x1 zero image; no_ph: it could not be made
static _Thread_local int g_first_sampled;
// The GPU: fences reserved and done; what waits for a fence (vka_after); the slots of the pool set; the views destroyed
static uint64_t g_last, g_done; static struct { uint64_t f; vka_img *im; } A[8192]; static int nA;
static VkImageView GPU[3][N]; static uint8_t dead[NV], idead[NV]; static VkImage vimg[NV], nexti; static VkImageView freev[NV]; static int nfree; static VkImageView nextv = 2;
static void img_destroy(void *a); static void vka_after(uint64_t f, void (*fn)(void *), void *a); static void img_retired(void *a) { img_destroy(a); }
#define vka_retire vka_after
static void memo_flush(void) {} static int g_scoped; static int join_scoped(void) { return 0; } static int g_pool_refresh = 1; static uint64_t g_pool_last_read; static uint64_t g_atlas_bytes;
static uint64_t vka_rp_prep_fence(void) { return 0; }
static uint64_t vka_fence_last(void) { return g_last; }
static uint64_t vka_done(void) { return g_done; }
static uint64_t vka_frame(void) { return g_last; }
static VkImageView vw(const vka_img *im) { return (VkImageView)(uintptr_t)im->views; }
static VkImage newi(void) { if (++nexti == NV) abort(); return nexti; }
static VkImageView newv(const vka_img *im) { VkImageView v = nfree ? freev[--nfree] : nextv++; if (nextv == NV) abort(); dead[v] = 0; vimg[v] = im->par ? im->par->img : im->img; return v; }   // the handle freed last comes back first, as drivers give them
static void img_destroy(void *a) { vka_img *im = a; if (im->zold) img_destroy(im->zold); if (!im->par) idead[im->img] = 1; if (vw(im)) { dead[vw(im)] = 1; freev[nfree++] = vw(im); } free(im); }
static void vka_after(uint64_t f, void (*fn)(void *), void *a) { if (f <= g_done) { fn(a); return; } if (nA == 8192) abort(); A[nA].f = f; A[nA++].im = a; }
static void complete(uint64_t f) { g_done = f; for (int i = 0; i < nA;) if (A[i].f <= f) { vka_img *im = A[i].im; A[i] = A[--nA]; img_destroy(im); } else i++; }
static smap_ent *map_get(uint64_t s) { return vksm_get(&g_smap, s); }
static void map_del(uint64_t s) { vksm_del(&g_smap, s); }
static void map_del_im(vka_img *im) { vksm_del_im(&g_smap, im); }
static void live_del(vka_img *im) { for (int i = 0; i < g_nlive; i++) if (g_live[i] == im) { g_live[i] = g_live[--g_nlive]; return; } }
static int nvn_pool_registration_live(const tex_t *t, uint64_t gen) { return t->pool->gen == gen; }
static int img_pool_dead(vka_img *im) { return im->pdead; }
static void nvn_pool_use(int on) { (void)on; }
static void im_unhold_locked(vka_img *im);
static int park_del(vka_img *im) { (void)im; return 0; } static int park_frames(void) { return 0; } static int park_add(vka_img *im) { (void)im; return 0; } static int park_drop_locked(vka_img *im) { (void)im; return 0; }
static int rc_on(void) { return 0; } static void rc_note(vka_img *im) { (void)im; } static int idlog_serial(uint64_t s) { (void)s; return 0; } static int idlog_id(int id) { (void)id; return 0; }
static int vka_atlas_on(void) { return 0; } static void atlas_write(int b, int id, uint64_t s) { (void)b; (void)id; (void)s; }
static int atlas_prefetch(void) { return 0; } static int light_atlas(const treg_ent *e) { (void)e; return 0; } static int storage_has_image(const treg_ent *e, vka_img **im) { (void)e; (void)im; return 0; }
static vka_fmt view_fmt(const treg_ent *e, const vka_img *im) { (void)e; (void)im; return (vka_fmt){0}; } static VkFormat sampled_need(VkFormat f, vka_img *im) { (void)f; (void)im; return 0; } static int img_remake(vka_img *im, VkCommandBuffer cb, VkFormat f, int s) { (void)im; (void)cb; (void)f; (void)s; return 0; }
static int atlas_view(const vka_img *im, VkImageView v) { return vw(im) == v; } static void null_pend_add(int id) { (void)id; }
static vka_img *live_first(const void *m, int *k) { (void)m; (void)k; return NULL; } static vka_img *live_next(vka_img *o, const void *m, int *k) { (void)o; (void)m; (void)k; return NULL; }
static int same_shape(vka_img *o, const tex_t *t, const vka_fmt *f, int x) { (void)o; (void)t; (void)f; (void)x; return 0; }
static int KIDS; static vka_img *PARENT;
static vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) {   // the image of a texture, made at its first use
    (void)cb; smap_ent *e = map_get(t->serial); vka_img *im = e ? e->im : NULL;
    if (!im) { im = calloc(1, sizeof *im); im->refs = 1; im->serial = t->serial; im->mem = t->mem; im->pool = t->pool; im->d = t->d; im->usage = VK_IMAGE_USAGE_STORAGE_BIT; im->first_fence = g_last; im->img = newi();
        if (KIDS && t->serial % 3 == 0) { if (!PARENT) { PARENT = calloc(1, sizeof *PARENT); PARENT->refs = 1; PARENT->img = newi(); } im->par = PARENT; PARENT->refs++; PARENT->nkids++; }   // an image over a level of another one (level_child)
        else g_live[g_nlive++] = im;
        vksm_put(&g_smap, t->serial, im); im->views = (void *)(uintptr_t)newv(im); }
    im->last_frame = vka_frame(); im->last_fence = g_last; return im;
}
int vka_ind_watch(void) { return 0; }
static void (*meanwhile)(void);   // what the game's threads do while write_tex has let the lock go
static VkImageView view_of(const treg_ent *e, vka_img *im, int a, int b, VkFormat c, void *f) { if (meanwhile) meanwhile(); (void)e; (void)a; (void)b; (void)c; (void)f; if (!im->views) im->views = (void *)(uintptr_t)newv(im); return vw(im); }
static int img_own(vka_img *im, VkCommandBuffer cb) { (void)im; (void)cb; return 1; }
static int img_storage_upgrade(vka_img *im, VkCommandBuffer cb, VkFormat f) { (void)im; (void)cb; (void)f; return 1; }
static VkFormat img_view_learn(const treg_ent *e, vka_img *im) { (void)e; (void)im; return 0; }
static int wbf_reg_writes(int a, int b) { (void)a; (void)b; return 0; } static int img_wb_kind(vka_img *im) { (void)im; return 0; } enum { VKA_SUP_BIND }; static void vka_img_written(vka_img *im, int k) { (void)im; (void)k; }
static void vka_qtrace(int k, ...) { (void)k; } enum { QT_SLOT };
// The last submission that used a slot's texture while the game had it, and the view it reads there. Zeros written before that submission is done are read by it
static struct { uint64_t f; VkImageView v; } USE[3][N]; static long early;
static void vkUpdate(uint64_t dev, uint32_t n, const VkWriteDescriptorSet *w, int c, void *p) { (void)dev; (void)c; (void)p; for (uint32_t i = 0; i < n; i++) { uint32_t b = w[i].dstBinding, k = w[i].dstArrayElement; VkImageView v = w[i].pImageInfo->imageView;
    if (v <= ZERO && USE[b][k].f > g_done && USE[b][k].v == GPU[b][k]) early++;
    GPU[b][k] = v; } }
static struct { void (*vkUpdateDescriptorSets)(uint64_t, uint32_t, const VkWriteDescriptorSet *, int, void *); } vk = {vkUpdate};
// Buffer textures through the pool (DM_VK_POOL_TBUF; vka_tbuf.c, here only what it promises: a copy's view lives while the last prepare's slots were given it, and goes with the
// submission that prepare starts once they were not)
static int TBUF; static vka_img *COPY[N]; static long copies;
static int vka_tbuf_pool_on(void) { return TBUF; }
static int vka_tex_id_is_buffer(int id) { return g_treg[id].t.serial && g_treg[id].t.d.target == NVN_TEXTURE_TARGET_BUFFER; }
static void copy_goes(int id) { if (COPY[id]) { vka_after(g_last, img_retired, COPY[id]); COPY[id] = NULL; } }
static VkImageView vka_tbuf_pool_view(int id, VkCommandBuffer cb, uint64_t prep, uint64_t last) {
    (void)cb; (void)prep; (void)last;
    if (rand() % 4 == 0) { copy_goes(id); return 0; }   // no longer read, over the limit, or its memory is not there
    if (!COPY[id]) { COPY[id] = calloc(1, sizeof *COPY[id]); COPY[id]->img = newi(); COPY[id]->views = (void *)(uintptr_t)newv(COPY[id]); copies++; }
    return vw(COPY[id]);
}
static void dirty(int **list, int *n, int *cap, uint8_t **flag, int nslots, int id);
static int *g_tdirty, g_ntd, g_tdcap; static uint8_t *g_tdflag;
'''
MAIN = r'''
// A submission's start (vka_tex_prepare): the fence it will have, then the slots
static void prepare(uint64_t cb) {
    pthread_mutex_lock(&g_tmu); ++g_last;
TABLES
    if (nw) vk.vkUpdateDescriptorSets(V.dev, (uint32_t)nw, w, 0, NULL);
    pthread_mutex_unlock(&g_tmu);
}
// An image's VkImage swapped for another (img_own)
static void swap(vka_img *im) {
    vka_img *n = calloc(1, sizeof *n); n->img = newi();
SWAP
    (void)nid;
}
// A streamed texture's levels change (img_rebase): the old image is kept while its slots wait for the new levels' content (slot_late_locked)
static void rebase(vka_img *im) {
    vka_img *old = calloc(1, sizeof *old); old->serial = im->serial; old->pool_named = im->pool_named; old->views = im->views; old->img = im->img; im->views = NULL; im->img = newi(); im->swap_fence = g_last + 2;
REBASE
    redirty_ids(im);
}
// The GPU runs what was recorded up to now: every slot any shader may read must hold a view that lives
static long bad;
static void gpu_reads(void) { for (int b = 0; b < 3; b += 2) for (int i = 0; i < N; i++) if (GPU[b][i] && (dead[GPU[b][i]] || idead[vimg[GPU[b][i]]])) bad++; }
static vka_img *image(const tex_t *t);
static void agree(void) { for (int b = 0; b < 3; b += 2) for (uint32_t i = 1; i < N && i < g_sv[b].n; i++) if (g_sv[b].e[i].v && (VkImageView)(uintptr_t)g_sv[b].e[i].v != GPU[b][i]) { printf("slot %u of %d: the memo and the set differ\n", i, b); exit(2); }
    for (int b = 0; b < 3; b += 2) for (uint32_t i = 1; RETIRE && i < N && i < g_sv[b].n; i++) if (!g_sv[b].e[i].v && vkps_at(g_sv, i << 2 | (uint32_t)b) && !vkps_at(g_sv, i << 2 | (uint32_t)b)->full && GPU[b][i] > ZERO) { printf("slot %u of %d: written with zeros, but the set has a view\n", i, b); exit(2); } }
static void reg(int id, const tex_t *t, int img) { treg_ent *e = &g_treg[id]; memset(e, 0, sizeof *e); e->t = *t; e->img = img; e->pgen = t->pool->gen; dirty(&g_tdirty, &g_ntd, &g_tdcap, &g_tdflag, MAXID, id); }
static vka_img *image(const tex_t *t) { smap_ent *e = map_get(t->serial); return e ? e->im : NULL; }
static tex_t T[N];
static vka_img *LATER[4096]; static int nlater;   // images another texture object keeps for some submissions
static void uses(void) { for (int i = 1; i < N; i++) { vka_img *im = T[i].serial ? image(&T[i]) : NULL; int b = g_treg[i].img ? 2 : 0; if (im && im->views && GPU[b][i] == vw(im)) { USE[b][i].f = g_last; USE[b][i].v = vw(im); } } }
static void finalize(int id) { vka_img *im = T[id].serial ? image(&T[id]) : NULL; if (T[id].serial) map_del(T[id].serial); if (im) unref_locked(im); T[id].serial = 0; }   // nvnTextureFinalize (mtl_tex_release)
static int fresh[12], nfresh;   // the textures registered since the last submission: their slots are the ones being written
static void game(void) { if (rand() % 6 == 0 && nfresh) finalize(fresh[rand() % nfresh]); }
int main(int argc, char **argv) {
    int mode = argc > 1 ? atoi(argv[1]) : 0, lag = argc > 2 ? atoi(argv[2]) : 3, ph_at = argc > 3 ? atoi(argv[3]) : 0, list_at = argc > 4 ? atoi(argv[4]) : 0; V.driver_id = 1; static pool_t P[8]; uint64_t serial = 0, gen = 0; srand(7); KIDS = mode == 4; TBUF = mode == 9;
    g_treg = calloc(N, sizeof *g_treg); g_pfb_st = calloc(MAXID, 1);
    for (int i = 0; i < 8; i++) P[i].gen = ++gen;
    for (int step = 0; step < 3000; step++) {
        no_ph = step < ph_at; no_list = step < list_at;
        nfresh = 0; for (int k = 0; k < 12; k++) {   // the game registers textures and draws with some of them
            int id = 1 + rand() % (N - 1); if (T[id].serial) { if (vka_tex_id_is_buffer(id)) { if (rand() % 3 == 0) T[id].serial = 0; } else if (rand() % 2) { vka_tex_get(&T[id], 0); dirty(&g_tdirty, &g_ntd, &g_tdcap, &g_tdflag, MAXID, id); } continue; }
            T[id] = (tex_t){.serial = ++serial, .mem = &T[id], .pool = &P[rand() % 8]}; fresh[nfresh++] = id; int list = TBUF && rand() % 2; if (list) T[id].d.target = NVN_TEXTURE_TARGET_BUFFER;
            reg(id, &T[id], mode == 3 || (!list && mode > 3 && rand() % 4 == 0)); if (!list) vka_tex_get(&T[id], 0);
        }
        if (mode == 6) meanwhile = game;
        for (int i = 1; TBUF && i < N; i++) if (COPY[i] && vka_tex_id_is_buffer(i)) dirty(&g_tdirty, &g_ntd, &g_tdcap, &g_tdflag, MAXID, i);   // (pfb_consume_locked)
        prepare(0); meanwhile = NULL;
        for (int i = 1; TBUF && i < N; i++) {
            if (!vka_tex_id_is_buffer(i)) copy_goes(i);   // (the ID is another texture's now)
            else if (GPU[0][i] > ZERO && (!COPY[i] || GPU[0][i] != vw(COPY[i]))) { printf("slot %d is a list's and names something else\n", i); return 8; } }
        agree(); gpu_reads(); uses();
        if (mode != 1 && mode != 2) finalize(1 + rand() % (N - 1));
        if ((mode == 1 || mode == 5) && rand() % 20 == 0) {   // a memory pool is finalized with its textures still registered
            pool_t *p = &P[rand() % 8]; vka_tex_drop_pool(p); for (int i = 1; i < N; i++) if (T[i].pool == p) T[i].serial = 0;
            p->gen = ++gen;
        }
        if ((mode == 2 || mode == 5) && g_nlive) img_evict_(g_live[rand() % g_nlive], 1, 0);   // evicted: its texture stays registered
        if (mode == 5 && g_nlive) swap(g_live[rand() % g_nlive]);
        if (mode == 8 && g_nlive) rebase(g_live[rand() % g_nlive]);
        if (mode == 5 && rand() % 3 == 0) {   // a texture moved to another storage under the same ID: its slot write may be put off (slot_late_locked)
            int j = 1 + rand() % (N - 1); vka_img *o = T[j].serial ? image(&T[j]) : NULL;
            if (o) { map_del(T[j].serial); T[j].serial = ++serial; reg(j, &T[j], g_treg[j].img); vka_tex_get(&T[j], 0); if (rand() % 2) swap(o); unref_locked(o); } }
        if (mode == 7) for (int k = 0; k < 4; k++) {   // an image swapped after its texture object went, another one (or a holder) keeping it
            int j = 1 + rand() % (N - 1); vka_img *o = T[j].serial ? image(&T[j]) : NULL; if (!o) continue;
            int held = rand() % 2; o->holds += held; map_del(T[j].serial); T[j].serial = 0; swap(o); if (held) im_unhold_locked(o); LATER[nlater++] = o; }
        while (nlater && rand() % 5) unref_locked(LATER[--nlater]);
        if (mode == 4 && PARENT && rand() % 8 == 0) {   // a parent's children finalized, then its VkImage swapped, or the parent let go too
            vka_img *q = PARENT; for (int i = 1; i < N; i++) { vka_img *c = T[i].serial ? image(&T[i]) : NULL; if (c && c->par == q) finalize(i); }
            if (rand() % 2 && !q->nkids) swap(q); if (rand() % 2) { PARENT = NULL; unref_locked(q); } }
        if (g_last > (uint64_t)lag && g_last - lag > g_done && rand() % 3) { complete(g_last - lag); gpu_reads(); }   // (now and then several submissions are done at once)
    }
    // Every texture used again and nothing released: each slot names its texture's image, not zeros
    if (TBUF && copies < 1000) { printf("%ld copies: the case was not met\n", copies); return 9; }
    for (int id = 1; id < N; id++) if (T[id].serial && !vka_tex_id_is_buffer(id)) { vka_tex_get(&T[id], 0); dirty(&g_tdirty, &g_ntd, &g_tdcap, &g_tdflag, MAXID, id); }
    for (int k = 0; k < 8; k++) { prepare(0); complete(g_last - 1); }
    for (int id = 1; id < N; id++) if (T[id].serial && !vka_tex_id_is_buffer(id) && T[id].pool->gen == g_treg[id].pgen && GPU[g_treg[id].img ? 2 : 0][id] != vw(image(&T[id]))) { printf("ID %d does not read its texture\n", id); return 3; }
    // No placeholder yet, or never: one image a binding stands in for it, and their parents; every other one that waited went. Once there is one, none of them stays
    int late = 0; for (vka_img *h = g_held; h; h = h->hnext) late += h->hfence + 64 < g_done;
    if (RETIRE && late > (ph_at >= 3000 ? 4 : 0)) { printf("%d images are kept for good\n", late); return 4; }
    if (ph_at >= 3000 && !late) { printf("nothing stands in for the placeholder: the case was not met\n"); return 5; }
    if (RETIRE && list_at && mode != 8 && (!reds || !listed)) { printf("no line for the list without memory\n"); return 6; }
    if (!list_at && reds) { printf("a line with memory there\n"); return 7; }
    printf("%ld %ld\n", bad, early); return 0;
}
'''


def cut(s, a, b='\n}\n'):
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def program():
    s = (VKA / 'vka_tex.c').read_text(encoding='utf-8')
    decl = next(l for l in s.split('\n') if l.startswith('static VkImageView g_null_view')) + '\n'
    fwd = '\n'.join(l for l in s.split('\n') if l.startswith(('static void img_let(vka_img *im, uint64_t f), ', 'static int slot_retire(void);'))) + '\n'
    tables = s[s.index('    if (g_nrel || g_rel_over) {'):]
    tables = tables[:tables.index('    for (int k = 0; k < g_nsd; k++) {')]
    slots = ''   # (none in the engine before the switch)
    if 'static int slot_retire(void) {' in s:
        slots = s[s.index('// 3DECKER-NX: an image that goes takes its views with it, and its slots kept them.'):]
        slots = '#define realloc list_realloc\n' + slots[:slots.index('// Slot id of binding b will hold v: 1 = write it')] + '#undef realloc\n'
    own = cut(s, 'static int img_own(vka_img *im, VkCommandBuffer cb) {')
    own = own[own.index('    VkImage oi = im->img;'):]
    rebase = s[s.index('    img_slots_to(im, old);\n'):]; rebase = rebase[:rebase.index('    vka_img_barrier(cb,')]
    own = own[:own.index('\n', own.index('    unsigned nid = redirty_ids(im);')) + 1].replace('vka_imem om', 'struct vka_mem om')
    code = [
        decl, fwd, 'static vkps g_sv[3];\n', '#define LOG_ON(g) 1\nstatic uint64_t now_ns(void) { static uint64_t t; return t += 1000; }\n',   # (the walks' times, for the log)
        cut(s, 'typedef struct { uint64_t calls, ids, ns; } idw_cnt;', '\n'), cut(s, 'static idw_cnt g_redirty_walk;', '\n'), cut(s, 'static idw_cnt g_rel_walk;', '\n'),
        cut(s, 'static void dirty(int **list, int *n, int *cap, uint8_t **flag, int nslots, int id) {'),
        cut(s, 'static void redirty_id(int id) {'), cut(s, 'static unsigned redirty_ids(vka_img *im) {'),
        cut(s, 'enum { ZOMB_FRAMES = 3', '\n'), cut(s, 'typedef struct { vka_img *im; uint64_t frame; int swapped; } zomb_t;', '\n'), cut(s, 'static zomb_t *g_zomb;', '\n'),
        cut(s, 'enum { REL_MAX = 1024 };', '\n'), cut(s, 'static uint64_t g_rel[REL_MAX];', '\n'), cut(s, 'static int zomb_keep_locked(vka_img *im) {'),
        cut(s, 'static void unref_locked(vka_img *im) {'), cut(s, 'static void img_evict_(vka_img *im, int ids, int reason) {'),
        cut(s, 'void vka_tex_drop_pool(const void *pool) {'), cut(s, 'static int treg_dead(int id, const treg_ent *e) {'),
        cut(s, 'static int tbuf_slot(int id) {', '\n'), 'static uint8_t slot_dim(const treg_ent *e); static uint64_t g_prep_n;\n',
        slots, cut(s, 'static int slot_put_locked(int b, int id, VkImageView v, uint64_t serial, ' + ('vka_img *im, ' if slots else '') + 'int why) {'), cut(s, 'static void tbuf_slot_clear_locked('),
        cut(s, 'static void write_tex(int id, VkCommandBuffer cb, VkWriteDescriptorSet *w, VkDescriptorImageInfo *ii, ' + ('vka_img **of) {' if slots else 'uint64_t *serial) {')),
        cut(s, 'static struct { int id; uint64_t old, ser, frame, prep; } g_late[64];', '\n'), cut(s, 'static int slot_late_locked(int id, uint64_t serial, uint64_t fresh, VkImageView v) {'),
        cut(s, 'static int u64_cmp(', '\n'), cut(s, 'static void slots_clear_locked(uint64_t *gone, int n) {'), cut(s, 'static void zomb_poll_locked(void) {'), cut(s, 'static void rel_rewrite_locked(void) {'),
        cut(s, 'static inline void im_unhold_locked(vka_img *im) {').replace('static inline', 'static'),
    ]
    return PRELUDE + ''.join(code) + MAIN.replace('TABLES', tables).replace('REBASE', rebase).replace('SWAP', own)


class PoolSlotRetire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = shutil.which('cc') or shutil.which('gcc')
        if not cls.cc:
            raise unittest.SkipTest('needs a C compiler')

    # per mode: slots read through a view that is destroyed, and slots written with zeros while a submission that uses their texture is not done
    def stale(self, retire, lag=3, null=0, ph=0, nolist=0):   # null: the driver takes null descriptors (slots_clear_locked then clears the slots of images that went)
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(program(), encoding='utf-8', newline='')
            b = subprocess.run([self.cc, '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread', f'-DRETIRE={retire}', f'-DNULLD={null}', '-DVKA_GROW_RED(w,n,s)=((void)0)', '-include', 'vka_treg.h', '-I', str(VKA), str(c), '-o', str(x)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[:6000])
            out = []
            # texture objects finalized; pools finalized; images evicted; image-table slots; level children; all of it with swapped images and put-off writes;
            # an image swapped once its texture went; finalized by another thread while the slots are being written (with the switch off that frees an image under the writer: not run)
            # 8: a streamed texture's levels change
            for mode in ('012345678' if retire else '012345'):
                r = subprocess.run([str(x), mode, str(lag), str(ph), str(nolist)], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                self.assertEqual(r.returncode, 0, f'mode {mode}: ' + r.stdout + r.stderr[:4000])
                out.append(tuple(int(v) for v in r.stdout.split()))
            if retire and not ph and not nolist:
                # 9: some IDs are buffer textures shaders read through the pool: no slot names a copy that went, nor a list's slot the texture the ID named before
                r = subprocess.run([str(x), '9', str(lag)], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, ['0']), 'mode 9: ' + r.stdout + r.stderr[:4000])
            return out

    def test_no_slot_keeps_a_freed_view_or_loses_one_in_use(self):
        for lag in (1, 3, 6):
            for null in (0, 1):
                with self.subTest(lag=lag, null=null):
                    self.assertEqual(self.stale(1, lag, null), [(0, 0)] * 9)

    def test_a_placeholder_that_cannot_be_made(self):
        # not for the first 1500 submissions, and never: one image let go stands in for it, a binding, and the others go
        for ph in (1500, 3000):
            with self.subTest(ph=ph): self.assertEqual(self.stale(1, 3, ph=ph), [(0, 0)] * 9)

    def test_no_memory_for_the_list_of_slots(self):   # the images wait, with their views, a line says so, and they go once there is some
        self.assertEqual(self.stale(1, nolist=1500), [(0, 0)] * 9)

    def test_the_fault_shows_with_the_switch_off(self):
        n = self.stale(0)
        self.assertTrue(all(k > 100 and not e for k, e in n), n)


if __name__ == '__main__':
    unittest.main()
