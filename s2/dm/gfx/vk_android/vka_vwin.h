// Windows over an NVN virtual pool (vka_mem.c "GPU buffers in a virtual pool"): the arithmetic that turns the physical memory behind a virtual range into the binds of one
// sparse buffer, free of Vulkan so that it can be tested alone (dm/host/tests/t_android_vwin.c). Addresses and sizes are bytes; g is the bind granule, a power of two
#ifndef VKA_VWIN_H
#define VKA_VWIN_H
#include <stdint.h>
typedef struct { uint64_t v, n, id, mem, moff, msz; } vkw_run;   // [v, v + n) is mapped to offset moff of memory mem (msz bytes long, id unique to it); id 0: mapped, but the GPU has no memory for it
typedef struct { uint64_t v, n, id, mem, moff; } vkw_piece;      // one bind, whole granules
typedef struct { uint64_t lo, hi; } vkw_span;
enum { VKW_BAD = 1024 };
typedef struct { int n; vkw_span s[VKW_BAD]; } vkw_bad;          // mapped bytes the binds do not show, by address

static inline void vkw_bad_add(vkw_bad *b, uint64_t lo, uint64_t hi) {   // (in address order; past the last slot the last span grows, so a byte left out is never missed)
    if (hi <= lo) return;
    if (b->n && (b->s[b->n - 1].hi >= lo || b->n == VKW_BAD)) { if (hi > b->s[b->n - 1].hi) b->s[b->n - 1].hi = hi; return; }
    b->s[b->n++] = (vkw_span){lo, hi};
}
static inline int vkw_bad_over(const vkw_bad *b, uint64_t lo, uint64_t hi) { for (int i = 0; i < b->n; i++) if (b->s[i].lo < hi && lo < b->s[i].hi) return 1; return 0; }
// One run (joined with those it follows on from) as a bind. A granule takes one bind: where two runs meet inside one, the second's bytes in it are not shown
static inline void vkw_emit(const vkw_run *r, uint64_t g, vkw_piece *out, int cap, int *np, vkw_bad *bad) {
    uint64_t end = r->v + r->n, in = r->v & (g - 1);
    if (in != (r->moff & (g - 1)) || *np == cap) { vkw_bad_add(bad, r->v, end); return; }
    uint64_t v0 = r->v - in, m0 = r->moff - in, v1 = (end + g - 1) & ~(g - 1), last = *np ? out[*np - 1].v + out[*np - 1].n : 0;
    if (v0 < last) { v0 += g; m0 += g; vkw_bad_add(bad, r->v, v0 < end ? v0 : end); }
    if (v1 > v0 && m0 + (v1 - v0) > r->msz) { v1 -= g; vkw_bad_add(bad, v1 > r->v ? v1 : r->v, end); }   // (the memory ends inside the last granule)
    if (v1 > v0) out[(*np)++] = (vkw_piece){v0, v1 - v0, r->id, r->mem, m0};
}
// The binds of runs sorted by address: at most cap; the count. *bad: what they leave out
static inline int vkw_plan(const vkw_run *r, int nr, uint64_t g, vkw_piece *out, int cap, vkw_bad *bad) {
    int np = 0; bad->n = 0;
    for (int i = 0; i < nr;) {
        vkw_run c = r[i++];
        if (!c.id) { vkw_bad_add(bad, c.v, c.v + c.n); continue; }
        while (i < nr && r[i].id == c.id && r[i].v == c.v + c.n && r[i].moff == c.moff + c.n) c.n += r[i++].n;
        vkw_emit(&c, g, out, cap, &np, bad);
    }
    return np;
}
static inline int vkw_same(const vkw_piece *a, const vkw_piece *b) { return a->v == b->v && a->n == b->n && a->id == b->id && a->moff == b->moff; }
static inline int vkw_has(const vkw_piece *p, int n, const vkw_piece *q) {   // q is one of p (sorted)
    int lo = 0, hi = n - 1;
    while (lo <= hi) { int m = (lo + hi) / 2; if (p[m].v == q->v) return vkw_same(&p[m], q); if (p[m].v < q->v) lo = m + 1; else hi = m - 1; }
    return 0;
}
// The next part of old piece o, from *at on, that no new piece covers: to be unbound. 0 = none left. (What a new piece covers is only bound over: two operations on the
// same bytes in one batch would have no order.) *j: a cursor over the new pieces, kept between old pieces
static inline int vkw_gone(const vkw_piece *o, const vkw_piece *nw, int nn, int *j, uint64_t *at, uint64_t *lo, uint64_t *hi) {
    uint64_t end = o->v + o->n; if (*at < o->v) *at = o->v;
    while (*at < end) {
        while (*j < nn && nw[*j].v + nw[*j].n <= *at) (*j)++;
        if (*j == nn || nw[*j].v >= end) { *lo = *at; *hi = *at = end; return 1; }
        if (nw[*j].v > *at) { *lo = *at; *hi = nw[*j].v; *at = nw[*j].v + nw[*j].n; return 1; }
        *at = nw[*j].v + nw[*j].n;
    }
    return 0;
}
#endif
