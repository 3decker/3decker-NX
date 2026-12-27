// Save states: hle_ueheap.c: random blocks from several threads: contents, alignment, sizes, the ranges of a state, a state put back
#define PLAT_ANDROID 1
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include "../hle_ueheap.c"
void die(const char *f, ...) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); abort(); }
static uint32_t rnd(uint32_t *s) { *s ^= *s << 13; *s ^= *s >> 17; *s ^= *s << 5; return *s; }
enum { N = 4000, ROUNDS = 400000 };
typedef struct { uint8_t *p; size_t n; uint8_t v; } blk;
static void check(const blk *b) { if (!b->p) return; for (size_t i = 0; i < b->n; i += b->n > 4096 ? 997 : 1) if (b->p[i] != b->v) { printf("content %p %zu\n", (void *)b->p, b->n); abort(); } assert(b->p[b->n - 1] == b->v); }
static blk *g_b[8];
static void *run(void *a) {
    uint32_t s = 77777u + (uint32_t)(uintptr_t)a * 991; blk *b = g_b[(uintptr_t)a];
    for (int k = 0; k < ROUNDS; k++) {
        blk *x = &b[rnd(&s) % N]; uint32_t w = rnd(&s) % 100; size_t n = w < 80 ? 1 + rnd(&s) % 600 : w < 96 ? 1 + rnd(&s) % 40000 : 1 + rnd(&s) % 3000000; check(x);
        if (x->p && (rnd(&s) & 3) == 0) { size_t old = x->n; uint8_t *q = ueh_realloc(x->p, n); assert(q); for (size_t i = 0; i < (old < n ? old : n); i += 31) assert(q[i] == x->v); x->p = q; x->n = n; memset(q, x->v, n); continue; }
        if (x->p) { ueh_free(x->p); x->p = NULL; continue; }
        uint32_t al = (rnd(&s) & 7) ? 16 : 16u << rnd(&s) % 13; x->p = ueh_alloc(n, al); assert(x->p && !((uintptr_t)x->p & (al - 1))); assert(ueh_size(x->p) >= n); if (al == 16) assert(ueh_size(x->p) == ueh_good(n)); x->n = n; x->v = (uint8_t)rnd(&s); memset(x->p, x->v, n);
    }
    return NULL;
}
int main(void) {
    assert(ueh_open()); pthread_t t[8]; for (int i = 0; i < 8; i++) g_b[i] = calloc(N, sizeof(blk));
    struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int i = 0; i < 8; i++) pthread_create(&t[i], NULL, run, (void *)(uintptr_t)i); for (int i = 0; i < 8; i++) pthread_join(t[i], NULL);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    static ss_range r[32768]; int n = dm_ss_ueheap_ranges(r, 32768); assert(n > 0); size_t sum = 0; for (int i = 0; i < n; i++) { sum += r[i].n; if (i) assert(r[i].a >= r[i - 1].a + r[i - 1].n); }
    size_t live = 0; for (int i = 0; i < 8; i++) for (int k = 0; k < N; k++) { blk *b = &g_b[i][k]; check(b); if (!b->p) continue; live += b->n; int in = 0; for (int j = 0; j < n; j++) in |= (uintptr_t)b->p >= r[j].a && (uintptr_t)b->p + b->n <= r[j].a + r[j].n; assert(in); }
    printf("%d ranges, %zu MB for %zu MB live, %.2f s\n", n, sum >> 20, live >> 20, (double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) / 1e9);
    // a state: everything copied away, the heap used on, the copy put back
    uint8_t **c = malloc((size_t)n * sizeof *c); for (int i = 0; i < n; i++) { c[i] = malloc(r[i].n); memcpy(c[i], (void *)r[i].a, r[i].n); }
    blk *sv[8]; for (int i = 0; i < 8; i++) { sv[i] = malloc(N * sizeof(blk)); memcpy(sv[i], g_b[i], N * sizeof(blk)); }
    for (int q = 0; q < 2; q++) {
        for (int i = 0; i < 8; i++) pthread_create(&t[i], NULL, run, (void *)(uintptr_t)i); for (int i = 0; i < 8; i++) pthread_join(t[i], NULL);
        for (int i = 0; i < n; i++) memcpy((void *)r[i].a, c[i], r[i].n); dm_ss_ueheap_loaded(); for (int i = 0; i < 8; i++) { memcpy(g_b[i], sv[i], N * sizeof(blk)); for (int k = 0; k < N; k++) check(&g_b[i][k]); }
    }
    for (int i = 0; i < 8; i++) for (int k = 0; k < N; k++) if (g_b[i][k].p) ueh_free(g_b[i][k].p);
    n = dm_ss_ueheap_ranges(r, 32768); sum = 0; for (int i = 1; i < n; i++) sum += r[i].n; printf("all freed: %zu KB in kept spans\n", sum >> 10); assert(sum < (80u << 20));
    puts("ueheap: ok"); return 0;
}
