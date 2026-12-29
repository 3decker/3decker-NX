// 3DECKER-NX: the Mali copy mode's ranges kept from one submission to the next (vka_mem.c vka_mali_sync_ro, vka_mali_sync_reset; DM_VK_MALI_UPLOAD_OPT), over the real write tracking
// (nvn_dirty.c) and real page protection. What a submission copies must be no older than the game's memory was when the submission began, whatever was copied before in pieces.
// With an argument it measures instead: a frame of read-only ranges, a share of them written by the game, copied each frame with the switch off and on (this computer's times)
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/mman.h>
typedef struct { const char *name; const uint8_t *base; } module_t;
static module_t *module_of(const void *p) { (void)p; return NULL; }
typedef struct { uint32_t numer, denom; } plat_timebase_t;
#define plat_timebase(t) ((t)->numer = (t)->denom = 1)
#define plat_abs_time() now_ns()
#define LOG(...) (printf(__VA_ARGS__), printf("\n"))
#define LOGQ(q, ...) LOG(__VA_ARGS__)
#define die(...) (LOG(__VA_ARGS__), abort())
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static int (*g_hook)(void *, int, void *);
static void dm_fault_hook_register(int (*f)(void *, int, void *)) { g_hook = f; }
static void dm_fault_explain_register(void (*f)(void *)) { (void)f; }
static void dm_guest_write_prep_register(void (*f)(void *, size_t)) { (void)f; }
static int plat_mem_read(uint64_t a, void *out, size_t n) { memcpy(out, (const void *)(uintptr_t)a, n); return 0; }   // (every page here can be read)
#include "dirty_body.h"   // nvn_dirty.c without its line that includes dm.h (Makefile)
#include "../../gfx/vk_android_mali/vka_ivlist.h"
#include "../../gfx/vk_android_mali/vka_upkeep.h"

enum { M6E_SRC_UBO = 1, M6E_SRC_SSBO, M6E_SRC_TBUF, M6E_SRC_VERTEX, M6DF_FT_RESET };
static struct { int mali_staging; } V = {1};
static int g_opt, g_hot, g_src = M6E_SRC_VERTEX;
static vkuk_tab g_mali_hot; static int mali_hot_on(void) { return g_opt && g_hot; } static void up_look_begin(uint32_t sub) { (void)sub; }
#define VKA_ENV(k, d) (d)
static int vka_mali_upload_opt_on(void) { return g_opt; }
static int vka_mali_up_src_get(void) { return g_src; }
static void vka_mali_ft_rec(int a, uint16_t b, int c, int d) { (void)a; (void)b; (void)c; (void)d; }
static struct { _Atomic uint64_t auth_surviving_resets, sync_cache_resets, upload_opt_dirty_misses, upload_opt_hits, upload_opt_bytes_avoided, sync_cache_hits, sync_cache_misses, sync_cache_collisions; } g_m5b_diag;
static _Atomic int g_gpu_auth_cnt; static _Atomic uint32_t g_mali_sync_epoch, g_mali_iv_gen;
static pthread_mutex_t g_mali_cache_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static vkiv_list g_mali_ivs;
typedef struct { uintptr_t lo, hi; uint8_t *mali_mapped; } seg_t; static seg_t g_sg[1];
static int sg_find(uintptr_t a) { return a >= g_sg[0].lo ? 0 : -1; }
static uint64_t nvn_sparse_gen(void) { return 0; }   // (no virtual pool here)
static void nvn_sparse_protect(const void *p, uint64_t a, uint64_t n) { (void)p; (void)a; (void)n; }
static int nvn_sparse_since(const void *p, uint64_t a, uint64_t n, uint64_t g, uint64_t s) { (void)p; (void)a; (void)n; (void)g; (void)s; return 1; }
#define MALI_SYNC_CACHE_SIZE 1024
static struct { uint64_t lo, hi; uint32_t epoch; uint8_t is_vpool; } g_mali_sync_cache[MALI_SYNC_CACHE_SIZE]; static uint32_t g_mali_sync_cache_ep;
static uint64_t g_copied;
static void mali_sync_ro_subtract_gpu_auth(uint64_t a, uint64_t n) { memcpy(g_sg[0].mali_mapped + (a - g_sg[0].lo), (const void *)(uintptr_t)a, n); g_copied += n; }
#include "uploadopt_body.h"   // vka_mali_sync_reset, mali_iv_insert_locked and vka_mali_sync_ro, cut from vka_mem.c (Makefile)

static void segv(int s, siginfo_t *i, void *u) { if (!g_hook || !g_hook(i->si_addr, 1, u)) { signal(s, SIG_DFL); } }
static uint8_t *M, *G;   // the game's memory, and the GPU's copy
static uint32_t g_s = 12345; static uint32_t rnd(uint32_t n) { g_s = g_s * 1664525u + 1013904223u; return (g_s >> 8) % n; }
#define AT(b, o) (*(volatile uint32_t *)((b) + (o)))
static int piece(int kept) {   // a small part is copied, the game writes it, then the whole is: the next submissions must see the write
    uint8_t *m = M + (kept ? 8u << 20 : 4u << 20), *g = G + (m - M); g_opt = 1; vka_mali_sync_reset();
    AT(m, 4096 * 3) = 1; vka_mali_sync_ro((uintptr_t)m + 4096 * 2, kept ? 65536 : 8192);
    AT(m, 4096 * 3) = 2; vka_mali_sync_ro((uintptr_t)m, 262144);
    vka_mali_sync_reset(); vka_mali_sync_ro((uintptr_t)m, 262144);
    if (AT(g, 4096 * 3) == 2) return 0;
    printf("FAIL: a write after a %s part was copied and before the whole was is never copied\n", kept ? "protected" : "small"); return 1;
}
enum { STEP = 4096, N = 512 };
static int sweep(int hot) {   // random ranges, sources, writes and submissions; one counter a page
    static uint32_t begun[N]; uint32_t c = 10; long hits = 0; g_hot = hot;
    g_opt = 1; vka_mali_sync_reset(); memset(begun, 0, sizeof begun);
    for (int o = 0; o < N; o++) AT(M, o * STEP) = c;
    for (int k = 0; k < 60000; k++) {
        if (!rnd(6)) { vka_mali_sync_reset(); for (int o = 0; o < N; o++) begun[o] = AT(M, o * STEP); }
        for (int w = rnd(3); w > 0; w--) AT(M, rnd(N) * STEP) = ++c;
        uint32_t n = 1 + rnd(rnd(3) ? 60 : 12), lo = rnd(N - n); g_src = rnd(5) ? M6E_SRC_VERTEX : rnd(2) ? M6E_SRC_TBUF : M6E_SRC_SSBO;
        uint64_t before = g_copied; vka_mali_sync_ro((uintptr_t)M + lo * STEP, n * STEP); hits += g_copied == before;
        for (uint32_t o = lo; o < lo + n; o++) if (AT(G, o * STEP) < begun[o]) { printf("FAIL: step %d: page %u of [%u, %u) is older than the submission\n", k, o, lo, lo + n); return 1; }
    }
    g_src = M6E_SRC_VERTEX; if (hits < 1000) { printf("FAIL: %ld ranges kept\n", hits); return 1; }
    return 0;
}
static uint32_t mix(uint32_t v) { v ^= v >> 16; v *= 0x45d9f3bu; v ^= v >> 16; v *= 0x45d9f3bu; return v ^ v >> 16; }
// pct of the ranges written each frame: always the same ones, or others each frame. The rounds of the ways alternate and each way's median is taken: other programs share this computer
static void measure(size_t total, size_t each, int pct, int same, int spread) {
    enum { WAYS = 3, ROUNDS = 7, FR = 12 }; size_t nr = total / each; double ms[WAYS][ROUNDS], mb[WAYS] = {0}, fl[WAYS] = {0};
    for (int r = 0; r < ROUNDS; r++) for (int w = 0; w < WAYS; w++) {
        g_opt = 0; vka_mali_sync_reset(); g_opt = w > 0; g_hot = w == 2; memset(&g_mali_hot, 0, sizeof g_mali_hot); uint64_t t = 0, f0 = 0, c0 = 0;
        for (int f = -8; f < FR; f++) {
            if (!f) { f0 = atomic_load(&g_faults); c0 = g_copied; t = 0; }
            uint64_t t0 = now_ns(); vka_mali_sync_reset();
            for (size_t i = 0; i < nr; i++) vka_mali_sync_ro((uintptr_t)M + i * (each + STEP), each);
            for (size_t i = 0; i < nr; i++) {
                if (mix((uint32_t)i * 7919u + (same ? 0 : (uint32_t)(f + 8 + r * 100) * 104729u)) % 100 >= (uint32_t)pct) continue;
                if (spread) AT(M, i * (each + STEP) + rnd((uint32_t)(each / STEP)) * STEP) = (uint32_t)f; else memset(M + i * (each + STEP), f, each);
            }
            t += now_ns() - t0;
        }
        ms[w][r] = t / 1e6 / FR; mb[w] += (g_copied - c0) / 1048576.0 / FR / ROUNDS; fl[w] += (double)(atomic_load(&g_faults) - f0) / FR / ROUNDS;
    }
    g_opt = 0; vka_mali_sync_reset();
    for (int w = 0; w < WAYS; w++) for (int a = 1; a < ROUNDS; a++) for (int b = a; b && ms[w][b] < ms[w][b - 1]; b--) { double x = ms[w][b]; ms[w][b] = ms[w][b - 1]; ms[w][b - 1] = x; }
    printf("%5zu KB, %3d %% written %-10s %-8s: off %5.1f ms | on %5.1f ms %5.1f MB %5.0f pages | on, hot ranges left alone %5.1f ms %5.1f MB %5.0f pages\n", each >> 10, pct, same ? "the same" : "others",
           spread ? "one page" : "whole", ms[0][ROUNDS / 2], ms[1][ROUNDS / 2], mb[1], fl[1], ms[2][ROUNDS / 2], mb[2], fl[2]);
}
static int rests(void) {   // a range written before every submission: few protections; one the game stops writing is kept again; one never written is never left alone
    g_opt = g_hot = 1; memset(&g_mali_hot, 0, sizeof g_mali_hot); uint8_t *a = M + (64u << 20), *b = a + 262144; int bad = 0;   // (the two touch)
    uint64_t f0 = atomic_load(&g_faults); long cold = 0, late = 0;
    for (int k = 0; k < 2000; k++) {
        if (k < 1200) AT(a, 4096) = (uint32_t)k + 1;
        vka_mali_sync_reset();
        vka_mali_sync_ro((uintptr_t)a, 262144); uint64_t c0 = g_copied; vka_mali_sync_ro((uintptr_t)b, 262144); cold += k > 0 && g_copied != c0;
        if (k == 1999) { c0 = g_copied; vka_mali_sync_reset(); vka_mali_sync_ro((uintptr_t)a, 262144); late = g_copied != c0; }
        if (AT(G + (a - M), 4096) != AT(a, 4096)) { puts("FAIL: an old copy of a range left alone"); return 1; }
    }
    uint64_t n = atomic_load(&g_faults) - f0;
    if (n > 1200) { printf("FAIL: %llu pages released for a range written 1200 times\n", (unsigned long long)n); bad = 1; }
    if (cold > 2) { printf("FAIL: the range beside it, never written, was copied %ld times\n", cold); bad = 1; }
    if (late) { puts("FAIL: the range is not kept again once the game leaves it alone"); bad = 1; }
    g_hot = 0; return bad;
}
static int share(void) {   // the sampled share of unchanged copies against the true one, and how much of the submission it takes
    static vkus s; int bad = 0; size_t each = 262144, nr = 400; uint8_t *was = G + (200u << 20), *now = M + (200u << 20);
    for (int pct = 0; pct <= 100; pct += 20) {
        memset(&s, 0, sizeof s); uint64_t most = 0; double spent = 0; int looks = 0;
        for (uint32_t sub = 0; sub < VKUS_EVERY * 60; sub++) {
            uint64_t w0 = s.seen[0]; vkus_begin(&s, sub); if (!s.on) continue;
            for (size_t i = 0; i < nr; i++) { size_t o = i % 400 * each; memset(now + o, 1 + (mix((uint32_t)(i + sub)) % 100 < (uint32_t)pct ? 0 : (int)(1 + sub % 200)), each); memset(was + o, 1, 1); }
            for (size_t i = 0; i < nr; i++) { size_t o = i * each; uint8_t c = now[o]; memset(was + o, c == 1 ? 1 : (uint8_t)(c + 1), each); vkus_look(&s, VKUS_KEEP, was + o, now + o, each, now_ns); }
            uint64_t t = VKUS_NS - s.left; if (t > most) most = t; spent += (double)t; looks++; if (s.seen[0] == w0) { puts("FAIL: a submission looked at gave nothing"); return 1; }
            if (looks == 12) break;
        }
        double got = 100.0 * (double)s.same[0] / (double)s.seen[0];
        if (got < pct - 6 || got > pct + 6) { printf("FAIL: %d %% unchanged, sampled %.1f %%\n", pct, got); bad = 1; }
        printf("share: %d %% unchanged, sampled %.1f %% (%.2f ms in one submission of %d, %.0f MB a submission)\n", pct, got, spent / looks / 1e6, VKUS_EVERY, nr * each / 1048576.0);
    }
    return bad;
}
int main(int argc, char **argv) {
    size_t size = 320u << 20; (void)argv; setenv("DM_DIRTY_FAULT_RUN_KB", "128", 1);   // (as on Android)
    struct sigaction sa = {0}; sa.sa_sigaction = segv; sa.sa_flags = SA_SIGINFO | SA_NODEFER; sigaction(SIGSEGV, &sa, NULL);
    M = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); G = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (M == MAP_FAILED || G == MAP_FAILED) { puts("FAIL: no memory"); return 1; }
    g_sg[0] = (seg_t){(uintptr_t)M, (uintptr_t)M + size, G}; nvn_dirty_add_range(M, size);
    if (argc > 1) {
        memset(M, 1, size); memset(G, 1, size);
        size_t e[] = {65536, 262144, 2097152}; int p[] = {0, 10, 25, 50, 75, 100};
        puts("150 MB of read-only ranges a frame, a submission each");
        for (int o = 0; o < 2; o++) for (int s = 0; s < 2; s++) for (int i = 0; i < 3; i++) for (int k = 0; k < 6; k++) measure(150u << 20, e[i], p[k], !o, s);
        return 0;
    }
    int bad = piece(0) + piece(1); bad += sweep(0) + sweep(1) + rests() + share();
    if (!bad) puts("t_android_mali_uploadopt: ok");
    return bad != 0;
}
