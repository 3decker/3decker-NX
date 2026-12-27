// Save states: the memory of Unreal's host allocator (hle_uemalloc.c) on Android, for save states (hle_savestate.c). The system's malloc puts an Unreal game's objects where no state can carry
// them, and at other addresses in every launch; this heap lies in one range at a fixed address with all its bookkeeping inside, so a state takes it whole and the pointers into it hold.
//   A block of up to 32 KB comes from a span: a run of pages cut into blocks of one size class, with a list of its free blocks (their first word names the next). Each of four arenas has
//     its spans and a lock per class; a thread keeps to one arena, and a block goes back to the arena it came from.
//   A larger block is a run of 16 KB pages of its own. Free runs are joined with their neighbours and kept in lists by size; one of 1 MB or more gives its memory back to the system.
// A thread is only ever stopped for a state outside of host functions, so no lock is held and no list is half changed in one
#include "hle.h"
#if PLAT_ANDROID
#include <linux/futex.h>
#include <stdatomic.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "hle_savestate.h"
#include "hle_ueheap.h"
#define AT 0x3800000000ull
enum { PS = 14, NPG = 1 << 20 /* 16 GB */, BINS = 21, ARENAS = 4, CLASSES = 40, SMALL = 32768, GIVE = 64 /* pages: 1 MB */ };
enum { K_NONE, K_FREE /* a free run's first page */, K_END /* its last, when it has more than one */, K_LARGE, K_SPAN, K_IN /* a page of a span, not the first */ };
typedef struct { uint32_t n; uint8_t kind, cls, arena, listed; uint32_t prev, next, head /* 1 + the first free block */, used, bump /* blocks never handed out */, back /* K_IN: pages to the span's first */; } pg_t;
typedef struct { _Atomic int v; } lock_t;
typedef struct { _Alignas(64) lock_t l; uint32_t spans; } part_t;   // 1 + the first span with a free block
typedef struct { lock_t l; uint32_t top, bin[BINS]; part_t p[ARENAS][CLASSES]; } heap_t;
_Static_assert(sizeof(pg_t) == 32, "pg_t");
static heap_t *H; static pg_t *P; static uint8_t *B; static uint32_t g_first, g_size[CLASSES]; static uint8_t g_cls[SMALL / 16 + 1]; static uint32_t g_hi;   // g_hi: pages ever used, this run
static void lk(lock_t *l) { int z = 0; if (atomic_compare_exchange_strong_explicit(&l->v, &z, 1, memory_order_acquire, memory_order_relaxed)) return;
    for (int i = 0; i < 60; i++) { z = 0; if (!atomic_load_explicit(&l->v, memory_order_relaxed) && atomic_compare_exchange_strong_explicit(&l->v, &z, 1, memory_order_acquire, memory_order_relaxed)) return; __asm__ volatile("isb"); }
    while (atomic_exchange_explicit(&l->v, 2, memory_order_acquire)) syscall(SYS_futex, &l->v, FUTEX_WAIT_PRIVATE, 2, NULL, NULL, 0); }
static void ul(lock_t *l) { if (atomic_exchange_explicit(&l->v, 0, memory_order_release) == 2) syscall(SYS_futex, &l->v, FUTEX_WAKE_PRIVATE, 1, NULL, NULL, 0); }
static uint8_t *addr(uint32_t p) { return B + ((size_t)p << PS); }
static uint32_t page_of(const void *p) { return (uint32_t)(((const uint8_t *)p - B) >> PS); }
int ueh_open(void) {
    if (H) return 1;
    uint8_t *m = mmap((void *)AT, (size_t)NPG << PS, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
    if (m != (uint8_t *)AT) { if (m != MAP_FAILED) munmap(m, (size_t)NPG << PS); return 0; }
    int c = 0; for (uint32_t s = 16; s <= 128; s += 16) g_size[c++] = s; for (uint32_t d = 128; d < SMALL; d *= 2) for (int q = 1; q <= 4; q++) g_size[c++] = d + d / 4 * (uint32_t)q;
    if (c != CLASSES) die("Unreal heap: %d size classes", c);
    for (uint32_t i = 0, k = 0; i <= SMALL / 16; i++) { while (g_size[k] < i * 16) k++; g_cls[i] = (uint8_t)k; }
    B = m; H = (heap_t *)m; P = (pg_t *)(m + ((sizeof(heap_t) + 63) & ~63ull)); g_first = (uint32_t)((((sizeof(heap_t) + 63) & ~63ull) + (size_t)NPG * sizeof(pg_t) + (1u << PS) - 1) >> PS); H->top = g_hi = g_first; return 1;
}
int ueh_owns(const void *p) { return H && (const uint8_t *)p >= B && (const uint8_t *)p < B + ((size_t)NPG << PS); }
// ---------- Runs of pages (H->l held) ----------
static int bin_of(uint32_t n) { int b = 31 - __builtin_clz(n); return b < BINS ? b : BINS - 1; }
static void run_out(uint32_t p) { pg_t *e = &P[p]; if (e->prev) P[e->prev].next = e->next; else H->bin[bin_of(e->n)] = e->next; if (e->next) P[e->next].prev = e->prev; e->kind = K_NONE; if (e->n > 1) P[p + e->n - 1].kind = K_NONE; }
static void run_in(uint32_t p, uint32_t n) { pg_t *e = &P[p]; int b = bin_of(n); e->n = n; e->kind = K_FREE; if (n > 1) { P[p + n - 1].kind = K_END; P[p + n - 1].n = n; } e->prev = 0; e->next = H->bin[b]; if (e->next) P[e->next].prev = p; H->bin[b] = p; }
static void run_give(uint32_t p, uint32_t n) {   // a run that is in use or new goes back
    if (p + n < H->top && P[p + n].kind == K_FREE) { uint32_t k = P[p + n].n; run_out(p + n); n += k; }
    if (p > g_first && (P[p - 1].kind == K_END || (P[p - 1].kind == K_FREE && P[p - 1].n == 1))) { uint32_t k = P[p - 1].n; p -= k; n += k; run_out(p); }
    if (p + n == H->top) { P[p].kind = K_NONE; H->top = p; } else run_in(p, n);
}
static uint32_t run_take(uint32_t n) {   // 0: none left
    for (int b = bin_of(n); b < BINS; b++) { int look = 0;
        for (uint32_t p = H->bin[b]; p && look < 64; p = P[p].next, look++) if (P[p].n >= n) { uint32_t k = P[p].n; run_out(p); if (k > n) run_in(p + n, k - n); return p; } }
    if (H->top + n > NPG) return 0;
    uint32_t p = H->top; H->top += n; if (H->top > g_hi) g_hi = H->top; return p;
}
static uint32_t pages(uint32_t n, uint32_t align, int kind) {   // a run for use, its first page a multiple of align
    lk(&H->l); uint32_t p = run_take(n + align - 1), q;
    if (p) { q = (p + align - 1) / align * align; if (q > p) { P[q].kind = K_LARGE; run_give(p, q - p); } if (p + align - 1 > q) run_give(q + n, p + align - 1 - q);
        P[q].n = n; P[q].kind = (uint8_t)kind; if (n > 1) P[q + n - 1].kind = K_NONE; p = q; }
    ul(&H->l); return p;
}
static void unpages(uint32_t p, uint32_t n) { if (n >= GIVE) madvise(addr(p), (size_t)n << PS, MADV_DONTNEED); lk(&H->l); run_give(p, n); ul(&H->l); }
// ---------- Blocks ----------
static int arena(void) { static _Atomic int next; static _Thread_local int me = -1; if (me < 0) me = atomic_fetch_add(&next, 1) % ARENAS; return me; }
static uint32_t span_pages(uint32_t size) { return size <= 1024 ? 4 : size <= 8192 ? 8 : 16; }
static uint32_t span_blocks(int c) { return (span_pages(g_size[c]) << PS) / g_size[c]; }
static void list_in(part_t *a, uint32_t s) { pg_t *e = &P[s]; e->prev = 0; e->next = a->spans; if (e->next) P[e->next].prev = s; a->spans = s; e->listed = 1; }
static void list_out(part_t *a, uint32_t s) { pg_t *e = &P[s]; if (e->prev) P[e->prev].next = e->next; else a->spans = e->next; if (e->next) P[e->next].prev = e->prev; e->listed = 0; }
static void *small(int c) {
    int ar = arena(); part_t *a = &H->p[ar][c]; uint32_t size = g_size[c]; lk(&a->l); uint32_t s = a->spans;
    if (!s) {
        uint32_t n = span_pages(size); if (!(s = pages(n, 1, K_SPAN))) { ul(&a->l); return NULL; }
        P[s].cls = (uint8_t)c; P[s].arena = (uint8_t)ar; P[s].head = P[s].used = P[s].bump = P[s].back = 0; for (uint32_t i = 1; i < n; i++) { P[s + i].kind = K_IN; P[s + i].back = i; }
        list_in(a, s);
    }
    pg_t *e = &P[s]; uint32_t i; uint8_t *b = addr(s);
    if (e->head) { i = e->head - 1; e->head = *(uint32_t *)(b + (size_t)i * size); } else i = e->bump++;
    if (++e->used == span_blocks(c)) list_out(a, s);
    ul(&a->l); return b + (size_t)i * size;
}
static void *large(size_t n, uint32_t align) { size_t k = (n + (1u << PS) - 1) >> PS; if (k >= NPG) return NULL; uint32_t p = pages((uint32_t)k, align > 1u << PS ? align >> PS : 1, K_LARGE); return p ? addr(p) : NULL; }
void *ueh_alloc(size_t n, uint32_t align) {   // align: a power of two, 16 at least
    if (n <= SMALL && align <= 1u << PS) { int c = g_cls[(n + 15) / 16]; if (align > 16) while (c < CLASSES && g_size[c] % align) c++; if (c < CLASSES) return small(c); }
    return large(n, align);
}
size_t ueh_size(const void *p) { const pg_t *e = &P[page_of(p)]; if (e->kind == K_LARGE) return (size_t)e->n << PS; e -= e->kind == K_IN ? e->back : 0; return g_size[e->cls]; }
size_t ueh_good(size_t n) { return n <= SMALL ? g_size[g_cls[(n + 15) / 16]] : (n + (1u << PS) - 1) & ~(((size_t)1 << PS) - 1); }
void ueh_free(void *p) {
    uint32_t s = page_of(p); pg_t *e = &P[s];
    if (e->kind == K_LARGE) { unpages(s, e->n); return; }
    if (e->kind == K_IN) { s -= e->back; e = &P[s]; }
    if (e->kind != K_SPAN) { static _Atomic int k; if (atomic_fetch_add(&k, 1) < 8) LOG("[RED] Unreal heap: %p is freed and is no block of it (kind %d)", p, e->kind); return; }
    int c = e->cls; uint32_t size = g_size[c], i = (uint32_t)((size_t)((uint8_t *)p - addr(s)) / size); part_t *a = &H->p[e->arena][c]; lk(&a->l);
    *(uint32_t *)(addr(s) + (size_t)i * size) = e->head; e->head = i + 1; int full = e->used-- == span_blocks(c);
    if (full) list_in(a, s);
    int drop = !e->used && (a->spans != s || e->next); if (drop) list_out(a, s);   // (one empty span is kept)
    ul(&a->l); if (drop) unpages(s, span_pages(size));
}
void *ueh_realloc(void *p, size_t n) {   // 16-byte alignment
    size_t old = ueh_size(p); if (n <= old && (n > old / 2 || old <= 64)) return p;
    uint32_t s = page_of(p), want = (uint32_t)((n + (1u << PS) - 1) >> PS);
    if (P[s].kind == K_LARGE && n > SMALL && n < (size_t)NPG << PS) {   // in place, where that can be
        uint32_t have = P[s].n; if (want == have) return p;
        if (want < have) { if (have - want >= GIVE) madvise(addr(s + want), (size_t)(have - want) << PS, MADV_DONTNEED); lk(&H->l); P[s].n = want; P[s + want].kind = K_LARGE; run_give(s + want, have - want); ul(&H->l); return p; }
        lk(&H->l); uint32_t nx = s + have, add = want - have; int ok = 0;
        if (nx < H->top && P[nx].kind == K_FREE && P[nx].n >= add) { uint32_t k = P[nx].n; run_out(nx); if (k > add) run_in(nx + add, k - add); ok = 1; }
        else if (nx == H->top && nx + add <= NPG) { H->top += add; if (H->top > g_hi) g_hi = H->top; ok = 1; }
        if (ok) { P[s].n = want; P[s + want - 1].kind = K_NONE; }
        ul(&H->l); if (ok) return p;
    }
    void *q = ueh_alloc(n, 16); if (!q) return NULL;
    memcpy(q, p, old < n ? old : n); ueh_free(p); return q;
}
// ---------- For a state, every game thread stopped ----------
int dm_ss_ueheap_ranges(ss_range *r, int max) {   // the bookkeeping and what is in use; small gaps go along. -1: more than max
    if (!H) return 0;
    int n = 0; if (max < 1) return -1;
    r[n++] = (ss_range){(uintptr_t)B, ((size_t)((uint8_t *)&P[H->top] - B) + 16383) & ~(size_t)16383};
    for (uint32_t p = g_first, from = 0, end = 0; ; ) {
        int stop = p >= H->top, fr = !stop && P[p].kind == K_FREE;
        if ((stop || (fr && P[p].n >= GIVE)) && from) { if (n >= max) return -1; r[n++] = (ss_range){(uintptr_t)addr(from), (size_t)(end - from) << PS}; from = 0; }
        if (stop) return n;
        if (!fr) { if (P[p].kind != K_LARGE && P[p].kind != K_SPAN) die("Unreal heap: page %u of %u is of kind %d", p, H->top, P[p].kind); if (!from) from = p; end = p + P[p].n; }
        p += P[p].n;
    }
}
void dm_ss_ueheap_loaded(void) {   // what the state has free: back to the system
    if (!H) return;
    for (uint32_t p = g_first; p < H->top; p += P[p].n) if (P[p].kind == K_FREE && P[p].n >= GIVE) madvise(addr(p), (size_t)P[p].n << PS, MADV_DONTNEED);
    if (g_hi > H->top) madvise(addr(H->top), (size_t)(g_hi - H->top) << PS, MADV_DONTNEED); else g_hi = H->top;
}
#endif
