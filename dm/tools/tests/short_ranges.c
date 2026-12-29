// 3DECKER-NX: test_short_ranges.py's program: the engine's own functions (engine.inc, taken out of vka_draw.c and vka_mem.c) over a small model of the memory: one guest range of
// two segments end to end. WITH_VK: the segments and the copies are buffers of a Vulkan device and a shader reads across the end
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define SEG 0x10000u
#define VLOG(...) (g_logs++)
#define VRED(...) (g_reds++)
#define VRED_ONCE(...) (g_reds++)
static int g_logs, g_reds, g_env = 1;
static int g_mjoin = -1; static int DM_GAME_MALI_COPY_JOIN = 1;   // the switch (-1: not set) and the profile
static int64_t env_(const char *k, int64_t d) { return !strcmp(k, "DM_VK_SHORT_RANGE") ? g_env : !strcmp(k, "DM_VK_MALI_JOIN") && g_mjoin >= 0 ? g_mjoin : d; }
#define VKA_ENV(k, d) env_(k, d)
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
static struct { VkDeviceSize sb_align, ub_align, sb_range; VkDevice dev; int bda, mali_staging, mali_policy; VkPhysicalDeviceMemoryProperties memp; } V = {.sb_align = 64, .ub_align = 256, .sb_range = 128u << 20, .mali_policy = 2};
static uint8_t *G; static uint64_t GA;                        // the guest's bytes: the pool [GA, GA + 2 SEG), then one page more that belongs to nothing
static uint8_t *g_scr; static VkBuffer g_scr_buf; static VkDeviceSize g_scr_at, g_scr_cap = 64u << 20; static int g_copies;
static int vka_scratch(VkDeviceSize n, VkDeviceSize al, vka_span *s) {
    g_scr_at = (g_scr_at + al - 1) / al * al; if (g_scr_at + n > g_scr_cap) g_scr_at = 0;
    *s = (vka_span){g_scr_buf, g_scr + g_scr_at, g_scr_at}; g_scr_at += n; g_copies++; return 1; }
// the GPU writes recorded: one, at [w_lo, w_hi); unknown: its bytes are the GPU's alone until done
static uint64_t w_lo, w_hi, w_seq, g_seq; static int w_unknown;
static uint64_t vka_tex_gw_seq(void) { return g_seq; }
static int vka_tex_gw_since(uint64_t a, uint64_t n, uint64_t seq) { return w_seq > seq && w_lo < a + n && a < w_hi; }
static int known(uint64_t a, uint64_t n) { return !(w_unknown && w_lo < a + n && a < w_hi); }
static int vka_tex_gw_overlay(uint64_t a, uint64_t n, void *out) { (void)out; return known(a, n); }
static int vka_tex_gw_known(uint64_t a, uint64_t n) { return known(a, n); }
static int vka_tex_gw_read(uint64_t a, uint64_t n, void *out) { memcpy(out, G + (a - GA), n); return known(a, n); }
static uint64_t nvn_sparse_run(uint64_t a, uint64_t n, uint64_t *p) { (void)n; (void)p; return a >> 60; }
static int vka_vp_maybe(uint64_t a) { return (int)(a >> 60); }
// the pools and the joins asked for
typedef struct { uintptr_t *lo; int n, cap; } seglist;
typedef struct { uint64_t id, mem, size; int lazy, all; seglist segs; } pool_ent;
static pool_ent g_pool[4]; static int g_npool; static pthread_mutex_t g_pmu = PTHREAD_MUTEX_INITIALIZER;
static int g_joins, g_rjoins, g_needs; static uint64_t g_now = 1;
static int g_clock; static uint64_t mono_ns(void) { struct timespec t; if (g_clock) clock_gettime(CLOCK_MONOTONIC, &t); return g_now; }   // (g_clock: read as the engine does, for the cost)
static int parts_placed(const pool_ent *p, uintptr_t a, uintptr_t e) { (void)a; (void)e; return p->all; }
static int join_queue(uint64_t id, uintptr_t a, uintptr_t e, const char *why) { (void)id; (void)a; (void)e; (void)why; g_joins++; return 1; }
static void rjoin_queue(uintptr_t a, uintptr_t e, const char *why) { (void)a; (void)e; (void)why; g_rjoins++; }
static int vka_pool_need_nowait(const void *a, uint64_t n, const char *why) { (void)a; (void)n; (void)why; g_needs++; return 1; }
// the segment table (join_shadow)
typedef struct { uintptr_t lo, hi; VkDeviceMemory mem; VkBuffer buf; VkDeviceAddress bda; int refs, fd_alias; void *ahb, *mali_mapped; int mali_cached; VkDeviceSize mem_size; } seg_t;
static seg_t g_sg[8]; static int g_nsg; static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER; static _Atomic uint64_t g_sg_gen; static _Atomic uint32_t vka_seg_gen; static uint64_t g_placed_bytes;
static struct { uint64_t lo, hi; } g_hole;
static int vkh_over(void *t, uint64_t lo, uint64_t hi) { (void)t; return g_hole.lo < hi && lo < g_hole.hi; }
static int sg_find(uintptr_t a) { int h = -1; for (int i = 0; i < g_nsg; i++) if (g_sg[i].lo <= a) h = i; return h; }
static void sg_insert(const seg_t *s) { int i = g_nsg; while (i > 0 && g_sg[i - 1].lo > s->lo) { g_sg[i] = g_sg[i - 1]; i--; } g_sg[i] = *s; g_nsg++; }
static int sl_add(seglist *l, uintptr_t lo) { if (l->n == l->cap) l->lo = realloc(l->lo, (size_t)(l->cap = l->cap * 2 + 4) * sizeof *l->lo); l->lo[l->n++] = lo; return 1; }
static int g_after, g_freed, g_nomem; typedef struct { seg_t s; uint64_t freed_id; } mali_gone;
static uint64_t freed_note(const seg_t *s, uint64_t fence) { return s->lo ^ fence ^ 0x5a; }
static void mali_seg_destroy(void *a) { mali_gone *g = a; if (g->freed_id != (g->s.lo ^ 7 ^ 0x5a)) abort(); free(g); }   // (vka_mem.c: what it is given is a noted give-back)
static uint64_t vka_fence_last(void) { return 7; }
static void vka_after(uint64_t f, void (*fn)(void *), void *a) { if (f == 8) g_after++; fn(a); }
static void seg_free(const seg_t *s, int w, uint64_t f) { (void)s; (void)w; (void)f; g_freed++; }
static VkResult mali_inval_range(VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkDeviceSize z) { (void)m; (void)o; (void)n; (void)z; return 0; }
static void mali_flush_range(VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkDeviceSize z) { (void)m; (void)o; (void)n; (void)z; }
static VkBuffer seg_buffer(uint64_t n) { return (VkBuffer)(uintptr_t)n; }
static VkResult f_req(VkDevice d, VkBuffer b, VkMemoryRequirements *r) { (void)d; *r = (VkMemoryRequirements){(VkDeviceSize)(uintptr_t)b, 64, 1}; return 0; }
static VkResult f_alloc(VkDevice d, const VkMemoryAllocateInfo *ai, const void *c, VkDeviceMemory *m) { (void)d; (void)c; if (g_nomem) return VK_ERROR_OUT_OF_DEVICE_MEMORY; *m = (VkDeviceMemory)(uintptr_t)malloc(ai->allocationSize); return 0; }
static VkResult f_bind(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize o) { (void)d; (void)b; (void)m; (void)o; return 0; }
static VkResult f_map(VkDevice d, VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkFlags f, void **p) { (void)d; (void)o; (void)n; (void)f; *p = (void *)(uintptr_t)m; return 0; }
static void f_unmap(VkDevice d, VkDeviceMemory m) { (void)d; (void)m; }
static void f_dbuf(VkDevice d, VkBuffer b, const void *c) { (void)d; (void)b; (void)c; }
static void f_free(VkDevice d, VkDeviceMemory m, const void *c) { (void)d; (void)c; free((void *)(uintptr_t)m); }
static VkDeviceAddress f_bda(VkDevice d, const VkBufferDeviceAddressInfo *i) { (void)d; (void)i; return 0; }
static struct { typeof(&f_req) vkGetBufferMemoryRequirements; typeof(&f_alloc) vkAllocateMemory; typeof(&f_bind) vkBindBufferMemory; typeof(&f_map) vkMapMemory; typeof(&f_unmap) vkUnmapMemory;
    typeof(&f_dbuf) vkDestroyBuffer; typeof(&f_free) vkFreeMemory; typeof(&f_bda) vkGetBufferDeviceAddress; } vk = {f_req, f_alloc, f_bind, f_map, f_unmap, f_dbuf, f_free, f_bda};
// a storage buffer's binding (ssbo_desc): two segments, [GA, GA + SEG) and what follows it
static VkBuffer g_seg_buf[2] = {(VkBuffer)(uintptr_t)0x11, (VkBuffer)(uintptr_t)0x22};
static uint64_t vka_gpu_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) {
    if (a < GA || a >= GA + 2 * SEG) return 0;
    int k = a >= GA + SEG; uint64_t r = GA + (uint64_t)(k + 1) * SEG - a; *b = g_seg_buf[k]; *o = a - GA - (uint64_t)k * SEG; return r < n ? r : n; }
#ifdef HOST_s2
enum { VKA_VP_SSBO = 1, VKA_VP_CS_SSBO = 2 };
static uint64_t vka_buffer_range(uint64_t a, uint64_t n, int use, int soft, VkBuffer *b, VkDeviceSize *o, uint64_t *p, int *whole) { (void)use; (void)soft; *p = a; *whole = 1; return vka_gpu_addr_run(a, n, b, o); }
static int vka_vp_on(int use) { (void)use; return 1; }
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) { *p = a; return vka_gpu_addr_run(a, n, b, o); }
static uint64_t ssbo_piece; static void ssbo_unplaced(uint64_t a, uint64_t n, int mapped) { (void)a; (void)n; (void)mapped; }
#define SSBO(a, n, w, bi) ssbo_desc(a, n, 0, w, bi, &(uint64_t){0})
#else
enum { UNP_STORAGE };
#define UNPLACED(k, a) ((void)(a))
static uint64_t vka_vwin_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { (void)a; (void)n; (void)b; (void)o; return 0; }
void mtl_pool_need(const void *a, uint64_t n, const char *why) { (void)a; (void)n; (void)why; }
#define SSBO(a, n, w, bi) ssbo_desc(a, n, w, bi)
#endif
#ifdef HOST_mali   // (its table of bindings: off, as outside the copy mode)
typedef struct { uint64_t addr, size, sub, gw_ep; uint32_t iv_gen, seg_gen; uint64_t ub_seq; int storage, valid; VkDescriptorBufferInfo bi; } sw_buf_ent_t;
static sw_buf_ent_t g_sw_buf[1]; static int g_sw_cache_on, g_sw_hash; static uint64_t g_sw_sub, g_sw_hit, g_sw_miss; static struct { struct { uint64_t seq; } q; } UB;
enum { M6E_SRC_SSBO };
static uint64_t vka_tex_gw_epoch(void) { return 0; }
static uint32_t vka_mali_iv_gen(void) { return 0; }
static uint32_t vkbm_slot(uint64_t a, uint64_t n, uint64_t s, int h) { (void)a; (void)n; (void)s; (void)h; return 0; }
static void vka_tex_gw_sync_cpu_to_gpu_src(uint64_t a, uint64_t n, int k, int src) { (void)a; (void)n; (void)k; (void)src; }
#endif
#include "engine.inc"

#define CHECK(c) do { if (!(c)) { printf("line %d: %s\n", __LINE__, #c); return 1; } } while (0)
static double secs(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec; }
static void again(void) { short_reset(); g_copies = g_joins = g_rjoins = g_needs = 0; w_lo = w_hi = w_seq = 0; w_unknown = 0; g_now += 1000000000000ull; }
static int functions(void) {
    VkBuffer b = 0; VkDeviceSize o = 0; uint64_t a = GA + SEG - 0x600, n = 0x750, run = 0x600;
    // a range across two parts, only read: copied once a submission, its join asked for at once
    again(); g_npool = 1; g_pool[0] = (pool_ent){.id = 1, .mem = GA, .size = 2 * SEG, .lazy = 1, .all = 1};
    CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && b == g_scr_buf && !(o % 256) && !memcmp(g_scr + o, G + (a - GA), n) && g_joins == 1 && g_copies == 1);
    VkDeviceSize o0 = o; CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && o == o0 && g_copies == 1 && g_joins == 1);
    // a GPU write of known bytes since: copied again; of unknown bytes: no copy, bound as before
    w_lo = a + 0x700; w_hi = w_lo + 4; w_seq = ++g_seq; CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && o != o0 && g_copies == 2);
    w_seq = ++g_seq; w_unknown = 1; CHECK(!short_fix(a, n, run, 0, 0, "t", &b, &o) && g_copies == 2);
    w_unknown = 0; short_reset(); CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && g_copies == 3);   // the next submission
    // the shader may write it: never a copy, the join is still asked for
    again(); CHECK(!short_fix(a, n, run, 1, 0, "t", &b, &o) && !g_copies && g_joins == 1);
    // the join asked for again after growing waits, not at every draw
    again(); uint64_t t0 = g_now; for (int i = 0; i < 100000; i++) { g_now = t0 + (uint64_t)i * 1000000; short_fix(a, n, run, 1, 0, "t", &b, &o); } CHECK(g_joins >= 6 && g_joins <= 11);
    // whole, off, a virtual address, too large: nothing. 2: the joins alone
    again(); CHECK(!short_fix(a, n, n, 0, 0, "t", &b, &o) && !short_fix(a, n, 0, 0, 0, "t", &b, &o) && !short_fix(a | 1ull << 60, n, run, 0, 0, "t", &b, &o) && !g_joins && !g_copies);
    g_env = 0; CHECK(!short_fix(a, n, run, 0, 0, "t", &b, &o) && !g_joins); g_env = 2; CHECK(!short_fix(a, n, run, 0, 0, "t", &b, &o) && g_joins == 1 && !g_copies);
    again(); g_env = 3; CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && !g_joins && g_copies == 1); g_env = 1;   // 3: the copies alone
    // past the end of a small pool (Breath of the Wild): no join; a storage buffer is copied, a vertex stream is bound as before
    again(); g_npool = 2; g_pool[0] = (pool_ent){.id = 1, .mem = GA, .size = SEG}; g_pool[1] = (pool_ent){.id = 2, .mem = GA + SEG, .size = SEG};
    CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && !g_joins && !g_rjoins && !short_fix(a, n, run, 0, 1, "t", &b, &o));
    again(); g_npool = 1; g_pool[0] = (pool_ent){.id = 1, .mem = GA, .size = 2 * SEG, .lazy = 1, .all = 1}; CHECK(short_fix(a, n, run, 0, 1, "t", &b, &o) && g_joins == 1);
#ifndef HOST_s2
    again(); g_pool[0].lazy = 0; short_fix(a, n, run, 1, 0, "t", &b, &o); CHECK(!g_joins && g_rjoins == 1);          // the pool placed whole after parts
    again(); g_pool[0].lazy = 1; g_pool[0].all = 0; short_fix(a, n, run, 1, 0, "t", &b, &o); CHECK(!g_joins && g_needs == 1);   // a part not placed yet
#endif
    again(); g_pool[0].lazy = 1; g_pool[0].all = 1;
    for (int i = 0; i < 200; i++) CHECK(short_fix(GA + (uint64_t)i * 64, n, run, 0, 0, "t", &b, &o) && !memcmp(g_scr + o, G + i * 64, n));   // more ranges than places for them
#ifdef HOST_mali
    V.memp.memoryTypeCount = 1; V.memp.memoryTypes[0].propertyFlags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_CACHED_BIT;
    V.mali_staging = 1;   // in the copy mode: without the joins nothing is asked for again, and the copy still stands in
    again(); DM_GAME_MALI_COPY_JOIN = 0; CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && !g_joins && g_copies == 1);
    again(); DM_GAME_MALI_COPY_JOIN = 1; CHECK(short_fix(a, n, run, 0, 0, "t", &b, &o) && g_joins == 1);
    for (int turn = 0; turn < 6; turn++) {   // 0: joined (the profile); 1: no memory; 2: a range given back inside; 3: the switch off; 4: a game without the key; 5: such a game with the switch on
        uint8_t *p[3]; g_nsg = 3; g_pool[0].segs.n = 0; g_after = 0;
        for (int i = 0; i < 3; i++) { p[i] = malloc(SEG); memcpy(p[i], G, SEG); memset(p[i], i + 1, 100);   // (bytes only the GPU's copy has)
            g_sg[i] = (seg_t){.lo = GA + (uintptr_t)i * SEG, .hi = GA + (uintptr_t)(i + 1) * SEG, .refs = 1, .mali_mapped = p[i], .mali_cached = 1, .mem_size = SEG}; sl_add(&g_pool[0].segs, g_sg[i].lo); }
        g_nomem = turn == 1; g_hole.lo = turn == 2 ? GA + 5 : 0; g_hole.hi = turn == 2 ? GA + 9 : 0; g_mjoin = turn == 3 ? 0 : turn == 5 ? 1 : -1; DM_GAME_MALI_COPY_JOIN = turn < 4;
        uint64_t gen = g_sg_gen; int r = join_shadow(0, 1, NULL);
        if (turn && turn != 5) CHECK(!r && g_nsg == 3 && g_sg[1].mali_mapped == p[1] && gen == g_sg_gen);
        else CHECK(r && g_nsg == 2 && g_sg[0].lo == GA && g_sg[0].hi == GA + 2 * SEG && g_sg[0].refs == 1 && g_sg[1].mali_mapped == p[2] && gen != g_sg_gen && g_after == 2
                   && !memcmp(g_sg[0].mali_mapped, p[0], SEG) && !memcmp((uint8_t *)g_sg[0].mali_mapped + SEG, p[1], SEG) && g_pool[0].segs.n == 2);
    }
    g_mjoin = -1; DM_GAME_MALI_COPY_JOIN = 1; V.mali_staging = 0; g_nomem = 0; g_hole.lo = g_hole.hi = 0;
#endif
    // the storage buffers of Mario Kart 8 Deluxe's and Breath of the Wild's logs, 0x750 bytes at the end of a small pool: the shader gets all of them; whole, in place;
    // one the shader may write: in place too, as far as its memory goes
    g_npool = 2; g_pool[0] = (pool_ent){.id = 1, .mem = GA, .size = SEG}; g_pool[1] = (pool_ent){.id = 2, .mem = GA + SEG, .size = SEG};
    const uint32_t left[] = {1792, 1536, 1280, 1024, 512, 4};
    for (int i = 0; i < 6; i++) {
        VkDescriptorBufferInfo bi = {0}; uint64_t at = SEG - left[i];
        again(); CHECK(SSBO(GA + at, 0x750, 0, &bi) && bi.range == 0x750 && bi.buffer == g_scr_buf && !memcmp(g_scr + bi.offset, G + at, 0x750) && g_copies == 1);
        CHECK(SSBO(GA + at, 0x750, 1, &bi) && bi.range == left[i] && bi.buffer == g_seg_buf[0] && bi.offset == at && g_copies == 1);
        CHECK(SSBO(GA + at - 0x750, 0x750, 0, &bi) && bi.range >= 0x750 && bi.buffer == g_seg_buf[0] && bi.offset == at - 0x750 && g_copies == 1);
    }
    // what a binding costs
    again(); g_clock = 1; enum { N = 2000000 }; volatile int sink = 0; double t; const uint64_t sz[] = {0x750, 65536, 1 << 20};
    t = secs(); for (int i = 0; i < N; i++) sink += short_fix(a, n, n, 0, 0, "t", &b, &o); printf("whole range: %.1f ns a binding\n", (secs() - t) * 1e9 / N);
    short_fix(a, n, run, 0, 0, "t", &b, &o);
    t = secs(); for (int i = 0; i < N; i++) sink += short_fix(a, n, run, 0, 0, "t", &b, &o); printf("cut range, copied already: %.1f ns\n", (secs() - t) * 1e9 / N);
    for (int k = 0; k < 3; k++) { t = secs(); for (int i = 0; i < 2000; i++) { short_reset(); sink += short_fix(GA, sz[k], 64, 0, 0, "t", &b, &o); } printf("cut range, the copy of %llu bytes: %.2f us\n", (unsigned long long)sz[k], (secs() - t) * 1e6 / 2000); }
    return 0;
}
#ifdef WITH_VK
#include <dlfcn.h>
static const uint32_t SPV[] = {0x07230203,0x00010000,0x000d000a,0x0000002a,0x00000000,0x00020011,0x00000001,0x0006000b,0x00000001,0x4c534c47,0x6474732e,0x3035342e,0x00000000,0x0003000e,0x00000000,0x00000001,0x0005000f,0x00000005,0x00000004,0x6e69616d,0x00000000,0x00060010,0x00000004,0x00000011,0x00000001,0x00000001,0x00000001,0x00040047,0x00000013,0x00000006,0x00000004,0x00040048,0x00000014,0x00000000,0x00000019,0x00050048,0x00000014,0x00000000,0x00000023,0x00000000,0x00030047,0x00000014,0x00000003,0x00040047,0x00000016,0x00000022,0x00000000,0x00040047,0x00000016,0x00000021,0x00000001,0x00040047,0x0000001a,0x00000006,0x00000004,0x00040048,0x0000001b,0x00000000,0x00000018,0x00050048,0x0000001b,0x00000000,0x00000023,0x00000000,0x00030047,0x0000001b,0x00000003,0x00040047,0x0000001d,0x00000022,0x00000000,0x00040047,0x0000001d,0x00000021,0x00000000,0x00040047,0x00000028,0x0000000b,0x00000019,0x00020013,0x00000002,0x00030021,0x00000003,0x00000002,0x00040015,0x00000006,0x00000020,0x00000000,0x0004002b,0x00000006,0x00000009,0x00000000,0x0004002b,0x00000006,0x00000010,0x000001d4,0x00020014,0x00000011,0x0003001d,0x00000013,0x00000006,0x0003001e,0x00000014,0x00000013,0x00040020,0x00000015,0x00000002,0x00000014,0x0004003b,0x00000015,0x00000016,0x00000002,0x00040015,0x00000017,0x00000020,0x00000001,0x0004002b,0x00000017,0x00000018,0x00000000,0x0003001d,0x0000001a,0x00000006,0x0003001e,0x0000001b,0x0000001a,0x00040020,0x0000001c,0x00000002,0x0000001b,0x0004003b,0x0000001c,0x0000001d,0x00000002,0x00040020,0x0000001f,0x00000002,0x00000006,0x0004002b,0x00000017,0x00000024,0x00000001,0x00040017,0x00000026,0x00000006,0x00000003,0x0004002b,0x00000006,0x00000027,0x00000001,0x0006002c,0x00000026,0x00000028,0x00000027,0x00000027,0x00000027,0x00050036,0x00000002,0x00000004,0x00000000,0x00000003,0x000200f8,0x00000005,0x000200f9,0x0000000a,0x000200f8,0x0000000a,0x000700f5,0x00000006,0x00000029,0x00000009,0x00000005,0x00000025,0x0000000b,0x000500b0,0x00000011,0x00000012,0x00000029,0x00000010,0x000400f6,0x0000000c,0x0000000b,0x00000000,0x000400fa,0x00000012,0x0000000b,0x0000000c,0x000200f8,0x0000000b,0x00060041,0x0000001f,0x00000020,0x0000001d,0x00000018,0x00000029,0x0004003d,0x00000006,0x00000021,0x00000020,0x00060041,0x0000001f,0x00000022,0x00000016,0x00000018,0x00000029,0x0003003e,0x00000022,0x00000021,0x00050080,0x00000006,0x00000025,0x00000029,0x00000024,0x000200f9,0x0000000a,0x000200f8,0x0000000c,0x000100fd,0x00010038};
#define FN(f) PFN_##f f = (PFN_##f)gi(in, #f)
static VkDevice dv; static PFN_vkCreateBuffer cb_; static PFN_vkGetBufferMemoryRequirements mr_; static PFN_vkAllocateMemory am_; static PFN_vkBindBufferMemory bb_; static PFN_vkMapMemory mm_; static int g_mt;
static VkBuffer mk(VkDeviceSize n, void **p) {
    VkBuffer b; VkDeviceMemory m; VkMemoryRequirements r; VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};
    if (cb_(dv, &bi, NULL, &b)) return 0;
    mr_(dv, b, &r); VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = r.size, .memoryTypeIndex = (uint32_t)g_mt};
    return am_(dv, &ai, NULL, &m) || bb_(dv, b, m, 0) || mm_(dv, m, 0, VK_WHOLE_SIZE, 0, p) ? 0 : b;
}
static int device(void) {
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW); if (!lib) { printf("skipped: no libvulkan\n"); return 0; }
    PFN_vkGetInstanceProcAddr gi = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr"); VkInstance in = NULL; FN(vkCreateInstance);
    VkApplicationInfo app = {VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_1}; VkInstanceCreateInfo ii = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app};
    if (vkCreateInstance(&ii, NULL, &in)) { printf("skipped: no instance\n"); return 0; }
    FN(vkEnumeratePhysicalDevices); FN(vkGetPhysicalDeviceProperties); FN(vkGetPhysicalDeviceMemoryProperties); FN(vkCreateDevice); FN(vkGetDeviceQueue); FN(vkCreateDescriptorSetLayout); FN(vkCreatePipelineLayout);
    FN(vkCreateShaderModule); FN(vkCreateComputePipelines); FN(vkCreateDescriptorPool); FN(vkAllocateDescriptorSets); FN(vkUpdateDescriptorSets); FN(vkCreateCommandPool); FN(vkAllocateCommandBuffers);
    FN(vkBeginCommandBuffer); FN(vkEndCommandBuffer); FN(vkCmdBindPipeline); FN(vkCmdBindDescriptorSets); FN(vkCmdDispatch); FN(vkQueueSubmit); FN(vkQueueWaitIdle);
    cb_ = (PFN_vkCreateBuffer)gi(in, "vkCreateBuffer"); mr_ = (PFN_vkGetBufferMemoryRequirements)gi(in, "vkGetBufferMemoryRequirements"); am_ = (PFN_vkAllocateMemory)gi(in, "vkAllocateMemory");
    bb_ = (PFN_vkBindBufferMemory)gi(in, "vkBindBufferMemory"); mm_ = (PFN_vkMapMemory)gi(in, "vkMapMemory");
    VkPhysicalDevice pd; uint32_t c = 1; VkResult pr = vkEnumeratePhysicalDevices(in, &c, &pd); if ((pr && pr != VK_INCOMPLETE) || !c) { printf("skipped: no device\n"); return 0; }
    VkPhysicalDeviceProperties pp; vkGetPhysicalDeviceProperties(pd, &pp); VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp); g_mt = -1;
    for (uint32_t i = 0; i < mp.memoryTypeCount && g_mt < 0; i++) if ((mp.memoryTypes[i].propertyFlags & 6) == 6) g_mt = (int)i;
    float one = 1; VkDeviceQueueCreateInfo qi = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueCount = 1, .pQueuePriorities = &one}; VkDeviceCreateInfo di = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi};
    if (vkCreateDevice(pd, &di, NULL, &dv)) { printf("skipped: no device\n"); return 0; }   // (queue family 0; robustBufferAccess off, as the engine)
    VkQueue q; vkGetDeviceQueue(dv, 0, 0, &q);
    void *s0, *s1, *whole, *out, *scr; VkBuffer b0 = mk(SEG, &s0), b1 = mk(SEG, &s1), bw = mk(2 * SEG, &whole), bo = mk(4096, &out), bs = mk(1 << 20, &scr);
    CHECK(b0 && b1 && bw && bo && bs);
    memcpy(s0, G, SEG); memcpy(s1, G + SEG, SEG); memcpy(whole, G, 2 * SEG); g_scr = scr; g_scr_buf = bs; g_scr_cap = 1 << 20; g_scr_at = 0;
    VkDescriptorSetLayoutBinding lb[2] = {{0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT}, {1, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT}};
    VkDescriptorSetLayoutCreateInfo li = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = 2, .pBindings = lb}; VkDescriptorSetLayout sl; CHECK(!vkCreateDescriptorSetLayout(dv, &li, NULL, &sl));
    VkPipelineLayoutCreateInfo pl = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &sl}; VkPipelineLayout lay; CHECK(!vkCreatePipelineLayout(dv, &pl, NULL, &lay));
    VkShaderModuleCreateInfo si = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof SPV, .pCode = SPV}; VkShaderModule sm; CHECK(!vkCreateShaderModule(dv, &si, NULL, &sm));
    VkComputePipelineCreateInfo ci = {VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO, .stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = sm, .pName = "main"}, .layout = lay};
    VkPipeline pipe; CHECK(!vkCreateComputePipelines(dv, 0, 1, &ci, NULL, &pipe));
    VkDescriptorPoolSize ps = {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 16}; VkDescriptorPoolCreateInfo dpi = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 8, .poolSizeCount = 1, .pPoolSizes = &ps}; VkDescriptorPool dp; CHECK(!vkCreateDescriptorPool(dv, &dpi, NULL, &dp));
    VkCommandPoolCreateInfo cpi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; VkCommandPool cp; CHECK(!vkCreateCommandPool(dv, &cpi, NULL, &cp));
    again(); g_npool = 1; g_pool[0] = (pool_ent){.id = 1, .mem = GA, .size = 2 * SEG, .lazy = 1, .all = 1};
    uint32_t at = SEG - 0x600, n = 0x750; const char *nm[3] = {"as before (cut at the segment's end)", "read through a copy", "joined into one segment"}; int good[3];
    for (int k = 0; k < 3; k++) {
        VkBuffer b = b0; VkDeviceSize o = at, r = 0x600;
        if (k == 1) { CHECK(short_fix(GA + at, n, r, 0, 0, "a storage buffer", &b, &o) && b == bs); r = n; }
        if (k == 2) { b = bw; r = n; }
        VkDescriptorSetAllocateInfo ai = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = dp, .descriptorSetCount = 1, .pSetLayouts = &sl}; VkDescriptorSet set; CHECK(!vkAllocateDescriptorSets(dv, &ai, &set));
        VkDescriptorBufferInfo bi[2] = {{b, o, r}, {bo, 0, VK_WHOLE_SIZE}}; VkWriteDescriptorSet w = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = set, .descriptorCount = 2, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = bi};
        w.descriptorCount = 1; vkUpdateDescriptorSets(dv, 1, &w, 0, NULL); w.dstBinding = 1; w.pBufferInfo = &bi[1]; vkUpdateDescriptorSets(dv, 1, &w, 0, NULL);
        VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .commandBufferCount = 1}; VkCommandBuffer cb; CHECK(!vkAllocateCommandBuffers(dv, &ca, &cb));
        VkCommandBufferBeginInfo be = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; memset(out, 0xEE, 4096); vkBeginCommandBuffer(cb, &be);
        vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe); vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, lay, 0, 1, &set, 0, NULL); vkCmdDispatch(cb, 1, 1, 1); vkEndCommandBuffer(cb);
        VkSubmitInfo su = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb}; CHECK(!vkQueueSubmit(q, 1, &su, 0) && !vkQueueWaitIdle(q));
        good[k] = 0; for (uint32_t i = 0; i < n / 4; i++) good[k] += ((uint32_t *)out)[i] == ((uint32_t *)(G + at))[i];
        printf("%s: %s: the shader read %d of %u words right (the first past the end: %#x, the game's: %#x)\n", pp.deviceName, nm[k], good[k], n / 4, ((uint32_t *)out)[0x600 / 4], ((uint32_t *)(G + at))[0x600 / 4]);
    }
    CHECK(good[0] == 0x600 / 4 && good[1] == (int)(n / 4) && good[2] == (int)(n / 4));
    return 0;
}
#endif
int main(void) {
    G = malloc(4 * SEG + (2u << 20)); for (uint32_t i = 0; i < SEG + (2u << 18); i++) ((uint32_t *)G)[i] = i * 2654435761u + 1;
    GA = (uint64_t)(uintptr_t)G; g_scr = malloc(g_scr_cap); g_scr_buf = (VkBuffer)(uintptr_t)0x55;
#ifdef WITH_VK
    return device();
#else
    return functions();
#endif
}
