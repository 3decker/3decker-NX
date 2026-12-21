/* See a32_low.h. */
#define _GNU_SOURCE
#include <string.h>
#include <sys/mman.h>
#include "a32_low.h"

void a32_low_init(a32_low *l, uint32_t page, uint32_t chunk, uint32_t (*reserve)(uint32_t), uint32_t (*heap_top)(uint32_t, uint32_t *)) {
    memset(l, 0, sizeof *l);
    pthread_mutex_init(&l->mu, NULL);
    l->page = page; l->chunk = (chunk + page - 1) & ~(page - 1); l->reserve = reserve; l->heap_top = heap_top;
}

/* a range [lo, hi) into the pool, merged with its neighbours; 0 when the pool's table is full (the range stays reserved, unused) */
static int pool_add(a32_low *l, uint32_t lo, uint32_t hi) {
    int i = 0;
    while (i < l->nfree && l->free[i].lo < lo) i++;
    int prev = i > 0 && l->free[i - 1].hi == lo, next = i < l->nfree && l->free[i].lo == hi;
    if (prev && next) { l->free[i - 1].hi = l->free[i].hi; memmove(&l->free[i], &l->free[i + 1], (size_t)(l->nfree - i - 1) * sizeof l->free[0]); l->nfree--; return 1; }
    if (prev) { l->free[i - 1].hi = hi; return 1; }
    if (next) { l->free[i].lo = lo; return 1; }
    if (l->nfree == A32_LOW_FREE_MAX) return 0;
    memmove(&l->free[i + 1], &l->free[i], (size_t)(l->nfree - i) * sizeof l->free[0]);
    l->free[i].lo = lo; l->free[i].hi = hi; l->nfree++;
    return 1;
}

/* the smallest pool range of need bytes or more: its block taken from its low end, 0 if none */
static uint32_t pool_take(a32_low *l, uint32_t need) {
    int best = -1;
    for (int i = 0; i < l->nfree; i++)
        if (l->free[i].hi - l->free[i].lo >= need && (best < 0 || l->free[i].hi - l->free[i].lo < l->free[best].hi - l->free[best].lo)) best = i;
    if (best < 0) return 0;
    uint32_t lo = l->free[best].lo;
    if (l->free[best].hi - lo == need) { memmove(&l->free[best], &l->free[best + 1], (size_t)(l->nfree - best - 1) * sizeof l->free[0]); l->nfree--; }
    else l->free[best].lo += need;
    return lo;
}

/* more room for a block of need bytes: a piece of chunk bytes from a free range (else just need), else the heap region's top */
static int grow(a32_low *l, uint32_t need) {
    uint32_t lo, size = need > l->chunk ? need : l->chunk;
    if (l->reserve && ((lo = l->reserve(size)) || (size > need && (lo = l->reserve(size = need))))) {
        if (!pool_add(l, lo, lo + size)) return 0;
        l->st.reserved += size; l->st.reserved_n++;
        return 1;
    }
    uint32_t got = 0;
    if (l->heap_top && (lo = l->heap_top(need, &got)) && got >= need) {
        if (!pool_add(l, lo, lo + got)) return 0;
        l->st.from_heap += got; l->st.from_heap_n++;
        return 1;
    }
    return 0;
}

void *a32_low_get(a32_low *l, size_t size) {
    if (!size || size > 0x80000000u) return NULL;
    uint32_t body = ((uint32_t)size + l->page - 1) & ~(l->page - 1), need = body + l->page;   /* the guard page below */
    pthread_mutex_lock(&l->mu);
    uint32_t lo = pool_take(l, need);
    if (!lo && grow(l, need)) lo = pool_take(l, need);
    if (!lo || mprotect((void *)(uintptr_t)(lo + l->page), body, PROT_READ | PROT_WRITE)) {
        if (lo) pool_add(l, lo, lo + need);
        l->st.fails++;
        pthread_mutex_unlock(&l->mu);
        return NULL;
    }
    l->st.used += need; l->st.used_n++; if (l->st.used > l->st.peak) l->st.peak = l->st.used;
    pthread_mutex_unlock(&l->mu);
    return (void *)(uintptr_t)(lo + l->page);
}

void a32_low_put(a32_low *l, void *p, size_t size) {
    if (!p) return;
    uint32_t body = ((uint32_t)size + l->page - 1) & ~(l->page - 1), lo = (uint32_t)(uintptr_t)p - l->page;
    /* no access again, and the pages are dropped (a fresh mapping over the same range: PROT_NONE without memory behind it) */
    mmap(p, body, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED, -1, 0);
    pthread_mutex_lock(&l->mu);
    pool_add(l, lo, lo + body + l->page);   /* a full table keeps the range reserved, unused, as before */
    l->st.used -= body + l->page; l->st.used_n--;
    pthread_mutex_unlock(&l->mu);
}

a32_low_stats a32_low_stats_get(a32_low *l) {
    pthread_mutex_lock(&l->mu);
    a32_low_stats s = l->st;
    s.free_total = s.free_largest = 0; s.free_n = (uint32_t)l->nfree;
    for (int i = 0; i < l->nfree; i++) {
        uint32_t n = l->free[i].hi - l->free[i].lo;
        s.free_total += n; if (n > s.free_largest) s.free_largest = n;
    }
    pthread_mutex_unlock(&l->mu);
    return s;
}
