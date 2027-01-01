// PEANUTS: the address index over the pending GPU writes (dm/gfx/vk_android/vka_spanix.h; vka_tex.c g_gw): random runs of the list's changes as vka_tex.c makes them
// (appends, the coalescing of an opaque write or an inline update into the newest place, commits, parts, the compaction of done writes), with every lookup made both
// ways after each change: the linear scans vka_tex.c made before and the walks over the index's candidates it makes now. The overlay's bytes, the upload's
// content and cap, vka_tex_gw_since and vka_tex_gw_tbuf_pending must be the same, and the overlay (newest first) refuses only where a byte map says an opaque
// write or a hazardous copy still shows; then sparse indexes asked for ranges wider than their cells, and the covered ranges
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android/vka_spanix.h"
#include "../../gfx/vk_android/vka_tbuf.h"
#include "../../gfx/vk_android/vka_gwtop.h"   // 3DECKER-NX
#include "../../gfx/vk_android/vka_parteff.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; if (fails < 20) { printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } } while (0)

static uint64_t rng = 0x9E3779B97F4A7C15ull;
static uint64_t rnd(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
static uint64_t below(uint64_t n) { return rnd() % n; }

enum { GW_COPY, GW_FILL, GW_UPDATE, GW_OPAQUE };
typedef struct { uint64_t lo, hi, src, seq, fence; uint32_t kind, value; uint8_t *data; uint8_t queued; uint64_t part; } gw_t;   // 3DECKER-NX: part
#define MEM (4u << 20)
static uint8_t mem[MEM];   // guest memory: what a copy reads at its source
static gw_t *g_gw; static int g_ngw, g_gwcap; static uint64_t g_gwseq = 1, done, pdone;
static int landed(const gw_t *w) { return vka_parteff_landed(w->fence, done, w->part, pdone); }   // 3DECKER-NX: vka_tex.c gw_landed

// The indexes as vka_tex.c keeps them
enum { GWIX_ALL, GWIX_TB, GWIX_TOP, GWIX_N };   // 3DECKER-NX: GWIX_TOP
static vksx g_gwix[GWIX_N] = {{.shift = 12, .max_cells = 64}, {.shift = 12, .max_cells = 64}, {.shift = 12, .max_cells = 64}};
static int g_mixed, g_use_mixed = 1; static long g_steps, g_again;
static uint64_t *g_gwbits[2];
static vksx_cover g_gwcov;
static int gwix_in(const gw_t *w, int k) { return k != GWIX_TB || (w->kind == GW_OPAQUE && w->value); }
static int gwix_hidden(const void *ctx, uint32_t p, uint64_t *lo, uint64_t *hi) { const gw_t *w = ctx, *x = &g_gw[p]; *lo = x->lo; *hi = x->hi; return x < w && vkgt_hides(w->lo, w->hi, w->fence, x->lo, x->hi, x->fence); }
static void gwix_unindex_from(int from) { for (int j = from; j < g_ngw; j++) for (int k = 0; k < GWIX_N; k++) if (gwix_in(&g_gw[j], k)) vksx_remove(&g_gwix[k], (uint32_t)j, g_gw[j].lo, g_gw[j].hi); }
static void gwix_index_from(int from) { for (int j = from; j < g_ngw; j++) for (int k = 0; k < GWIX_N; k++) if (gwix_in(&g_gw[j], k)) {
    if (k == GWIX_TOP) { if (vkgt_mixed(j > 0, j ? g_gw[j - 1].fence : 0, g_gw[j].fence)) g_mixed = 1; vksx_hide(&g_gwix[k], g_gw[j].lo, g_gw[j].hi, gwix_hidden, &g_gw[j]); }
    vksx_insert(&g_gwix[k], (uint32_t)j, g_gw[j].lo, g_gw[j].hi); } }
static const uint64_t *gwix_query(int k, int depth, uint64_t a, uint64_t b) { vksx_query(&g_gwix[k], a, b, (uint32_t)g_ngw, g_gwbits[depth]); return g_gwbits[depth]; }
static void gw_grow(void) {
    if (g_ngw < g_gwcap) return;
    g_gwcap = g_gwcap ? 2 * g_gwcap : 256; g_gw = realloc(g_gw, (size_t)g_gwcap * sizeof *g_gw);
    for (int d = 0; d < 2; d++) g_gwbits[d] = realloc(g_gwbits[d], (size_t)(g_gwcap + 63) / 64 * sizeof *g_gwbits[d]);
}

// vka_tex.c gw_add, with its two coalescing paths
static void gw_add(int kind, uint64_t dst, uint64_t n, uint64_t src, uint32_t value, const uint8_t *data) {
    gw_grow();
    if (kind == GW_OPAQUE)
        for (int i = g_ngw - 1; i >= 0 && i >= g_ngw - 16 && !g_gw[i].fence; i--) if (g_gw[i].kind == GW_OPAQUE && g_gw[i].lo == dst && g_gw[i].hi == dst + n) {
            gwix_unindex_from(i);
            gw_t w = g_gw[i]; memmove(&g_gw[i], &g_gw[i + 1], (size_t)(g_ngw - 1 - i) * sizeof *g_gw); w.seq = g_gwseq++; w.part = 0; w.value |= value; g_gw[g_ngw - 1] = w;
            gwix_index_from(i); return; }
    if (kind == GW_UPDATE)
        for (int i = g_ngw - 1; i >= 0 && i >= g_ngw - 16 && !g_gw[i].fence; i--) {
            if (g_gw[i].kind == GW_COPY) break;
            if (g_gw[i].kind == GW_UPDATE && g_gw[i].lo == dst && g_gw[i].hi == dst + n && g_gw[i].data) {
                memcpy(g_gw[i].data, data, (size_t)n);
                gwix_unindex_from(i);
                gw_t w = g_gw[i]; memmove(&g_gw[i], &g_gw[i + 1], (size_t)(g_ngw - 1 - i) * sizeof *g_gw); w.seq = g_gwseq++; w.part = 0; g_gw[g_ngw - 1] = w;
                gwix_index_from(i); return;
            }
            if (g_gw[i].lo < dst + n && dst < g_gw[i].hi) break;
        }
    uint8_t *cp = NULL; if (kind == GW_UPDATE) { cp = malloc(n); memcpy(cp, data, n); }
    g_gw[g_ngw++] = (gw_t){dst, dst + n, src, g_gwseq++, 0, (uint32_t)kind, value, cp, 0, 0};
    gwix_index_from(g_ngw - 1);
}
static void commit(uint64_t fence) { for (int i = g_ngw - 1; i >= 0 && !g_gw[i].fence; i--) g_gw[i].fence = fence; }
// 3DECKER-NX: a part that takes effects with it gives its number to the writes so far (vka_tex_gw_part_seq); a store log's entry comes in with its own fence (gml_entry)
static void part_seq(uint64_t p) { for (int i = g_ngw - 1; i >= 0 && !g_gw[i].fence && !g_gw[i].part; i--) g_gw[i].part = p; }
static void logged(uint64_t lo, uint64_t hi, uint64_t fence) { gw_grow(); g_gw[g_ngw++] = (gw_t){lo, hi, 0, g_gwseq++, fence, GW_OPAQUE, 0, NULL, 0, 0}; gwix_index_from(g_ngw - 1); }
static void part(void) { for (int i = g_ngw - 1; i >= 0 && !g_gw[i].fence && !g_gw[i].queued; i--) g_gw[i].queued = 1; }
static void retire(void) {   // vka_tex_prepare: the done writes leave
    int k = 0;
    for (int i = 0; i < g_ngw; i++) { gw_t *w = &g_gw[i]; if (!w->fence || w->fence > done) { g_gw[k++] = *w; continue; } free(w->data); }
    if (k != g_ngw) { g_ngw = k; for (int x = 0; x < GWIX_N; x++) vksx_clear(&g_gwix[x]); g_mixed = 0; gwix_index_from(0); }
}

// ---- Before: the linear scans
static int src_over_old(int i, uint64_t s, uint64_t n) {
    for (int j = i + 1; j < g_ngw; j++) { const gw_t *x = &g_gw[j]; if (landed(x) || (!x->fence && !x->queued)) continue; if (x->lo < s + n && x->hi > s) return 1; }
    return 0;
}
static int overlay_old(uint64_t a, uint64_t n, uint8_t *c) {
    uint64_t b = a + n; int ok = 1;
    for (int i = 0; i < g_ngw; i++) {
        const gw_t *w = &g_gw[i];
        if (landed(w)) continue;
        if (w->hi <= a || w->lo >= b) continue;
        if (w->kind == GW_OPAQUE) { ok = 0; break; }
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        if (w->kind == GW_COPY) {
            for (int j = 0; j < i; j++) { const gw_t *x = &g_gw[j]; if (!landed(x) && x->lo < w->src + (hi - w->lo) && x->hi > w->src + (lo - w->lo)) { ok = 0; break; } }
            if (!ok || src_over_old(i, w->src + (lo - w->lo), hi - lo)) { ok = 0; break; }
            if (c) memcpy(c + (lo - a), mem + w->src + (lo - w->lo), hi - lo);
        } else if (c && w->kind == GW_FILL) { for (uint64_t k = lo; k < hi; k++) { uint32_t v = w->value; c[k - a] = ((const uint8_t *)&v)[(k - w->lo) & 3]; } }
        else if (c && w->kind == GW_UPDATE) memcpy(c + (lo - a), w->data + (lo - w->lo), hi - lo);
    }
    return ok;
}
// Every pending write over [a, a + n) applied oldest first, opaque ones skipped and nothing refused: the bytes, wherever the newest write over each is not opaque
static void overlay_all(uint64_t a, uint64_t n, uint8_t *c) {
    uint64_t b = a + n;
    for (int i = 0; i < g_ngw; i++) {
        const gw_t *w = &g_gw[i];
        if (landed(w) || w->hi <= a || w->lo >= b) continue;
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        if (w->kind == GW_COPY) memcpy(c + (lo - a), mem + w->src + (lo - w->lo), hi - lo);
        else if (w->kind == GW_FILL) { for (uint64_t k = lo; k < hi; k++) { uint32_t v = w->value; c[k - a] = ((const uint8_t *)&v)[(k - w->lo) & 3]; } }
        else if (w->kind == GW_UPDATE) memcpy(c + (lo - a), w->data + (lo - w->lo), hi - lo);
    }
}
// The answer from a byte map: refused when the newest pending write over some byte is opaque, or a copy whose source a pending write changes
static int overlay_ref(uint64_t a, uint64_t n) {
    static int last[4096]; uint64_t b = a + n;
    for (uint64_t k = 0; k < n; k++) last[k] = -1;
    for (int i = 0; i < g_ngw; i++) {
        const gw_t *w = &g_gw[i];
        if (landed(w) || w->hi <= a || w->lo >= b) continue;
        for (uint64_t k = (w->lo > a ? w->lo : a); k < (w->hi < b ? w->hi : b); k++) last[k - a] = i;
    }
    for (uint64_t k = 0; k < n; k++) {
        int i = last[k]; if (i < 0) continue;
        const gw_t *w = &g_gw[i];
        if (w->kind == GW_OPAQUE) return 0;
        if (w->kind != GW_COPY) continue;
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        for (int j = 0; j < i; j++) { const gw_t *x = &g_gw[j]; if (!landed(x) && x->lo < w->src + (hi - w->lo) && x->hi > w->src + (lo - w->lo)) return 0; }
        if (src_over_old(i, w->src + (lo - w->lo), hi - lo)) return 0;
    }
    return 1;
}
static uint8_t *content_old(uint64_t a, uint64_t n, uint64_t *seen) {
    uint64_t b = a + n, cap = g_gwseq - 1; uint8_t *c = NULL;
    for (int i = 0; i < g_ngw; i++) {
        gw_t *w = &g_gw[i];
        if (landed(w)) continue;
        if (w->hi <= a || w->lo >= b) continue;
        if (w->kind == GW_OPAQUE) { if (w->seq - 1 < cap) cap = w->seq - 1; continue; }
        if (!c) { c = malloc(n); memcpy(c, mem + a, n); }
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        if (w->kind == GW_FILL) { for (uint64_t k = lo; k < hi; k++) { uint32_t v = w->value; c[k - a] = ((const uint8_t *)&v)[(k - w->lo) & 3]; } }
        else if (w->kind == GW_UPDATE) memcpy(c + (lo - a), w->data + (lo - w->lo), hi - lo);
        else {
            for (int j = 0; j < i; j++) { const gw_t *x = &g_gw[j]; if (!landed(x) && x->lo < w->src + (hi - w->lo) && x->hi > w->src + (lo - w->lo)) { if (w->seq - 1 < cap) cap = w->seq - 1; break; } }
            if (src_over_old(i, w->src + (lo - w->lo), hi - lo)) { if (w->seq - 1 < cap) cap = w->seq - 1; continue; }
            memmove(c + (lo - a), mem + w->src + (lo - w->lo), hi - lo);
        }
    }
    *seen = cap; return c;
}
static int since_old(uint64_t a, uint64_t n, uint64_t seq) {
    int r = 0;
    for (int i = g_ngw - 1; i >= 0 && !r; i--) { if (g_gw[i].seq <= seq) break; r = g_gw[i].lo < a + n && a < g_gw[i].hi; }
    return r;
}
static int tbuf_old(uint64_t a, uint64_t n) {
    int r = 0;
    for (int i = g_ngw - 1; i >= 0 && !r; i--) r = vka_tbuf_gw_pending(g_gw[i].lo, g_gw[i].hi, g_gw[i].fence, g_gw[i].kind == GW_OPAQUE && g_gw[i].value, a, a + n, done);
    return r;
}

// ---- Now: vka_tex.c's walks over the index
static int gw_src_overwritten(int i, uint64_t s, uint64_t n) {
    const uint64_t *cand = gwix_query(GWIX_ALL, 1, s, s + n);
    for (int j = vksx_next(cand, g_ngw, i + 1); j >= 0; j = vksx_next(cand, g_ngw, j + 1)) {
        const gw_t *x = &g_gw[j];
        if (landed(x) || (!x->fence && !x->queued)) continue;
        if (x->lo < s + n && x->hi > s) return 1;
    }
    return 0;
}
static void gw_put(const gw_t *w, uint8_t *c, uint64_t a, uint64_t lo, uint64_t hi) {
    if (w->kind == GW_COPY) memcpy(c + (lo - a), mem + w->src + (lo - w->lo), hi - lo);
    else if (w->kind == GW_FILL) { for (uint64_t k = lo; k < hi; k++) { uint32_t v = w->value; c[k - a] = ((const uint8_t *)&v)[(k - w->lo) & 3]; } }
    else if (w->kind == GW_UPDATE) memcpy(c + (lo - a), w->data + (lo - w->lo), hi - lo);
}
static int overlay_by(int ix, uint64_t a, uint64_t n, uint8_t *c) {   // 3DECKER-NX: ix
    uint64_t b = a + n; int ok = 1;
    if (ix == GWIX_TOP && g_mixed && g_use_mixed) ix = GWIX_ALL;
    const uint64_t *cand = gwix_query(ix, 0, a, b);
    g_gwcov.n = 0;
    for (int i = vksx_prev(cand, g_ngw - 1); i >= 0; i = vksx_prev(cand, i - 1)) {
        const gw_t *w = &g_gw[i];
        g_steps++;
        if (ix == GWIX_TOP && w->part && w->lo < b && w->hi > a && !(w->fence && w->fence <= done) && landed(w)) { g_again++; ix = GWIX_ALL; cand = gwix_query(ix, 0, a, b); g_gwcov.n = 0; i = g_ngw; continue; }
        if (landed(w) || w->hi <= a || w->lo >= b) continue;
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        if (vksx_covers(&g_gwcov, lo, hi)) continue;
        if (w->kind == GW_OPAQUE) { ok = 0; break; }
        if (w->kind == GW_COPY) {
            const uint64_t *before = gwix_query(GWIX_ALL, 1, w->src + (lo - w->lo), w->src + (hi - w->lo));
            for (int j = vksx_next(before, i, 0); j >= 0; j = vksx_next(before, i, j + 1)) {
                const gw_t *x = &g_gw[j];
                if (!landed(x) && x->lo < w->src + (hi - w->lo) && x->hi > w->src + (lo - w->lo)) { ok = 0; break; }
            }
            if (!ok || gw_src_overwritten(i, w->src + (lo - w->lo), hi - lo)) { ok = 0; break; }
        }
        if (c) for (uint64_t p = lo, q; vksx_uncovered(&g_gwcov, &p, hi, &q); p = q) gw_put(w, c, a, p, q);
        if (!vksx_cover_add(&g_gwcov, lo, hi)) { ok = 0; break; }
        if (vksx_covers(&g_gwcov, a, b)) break;
    }
    return ok;
}
static int overlay_new(uint64_t a, uint64_t n, uint8_t *c) { return overlay_by(GWIX_ALL, a, n, c); }
static uint8_t *content_new(uint64_t a, uint64_t n, uint64_t *seen) {
    uint64_t b = a + n, cap = g_gwseq - 1; uint8_t *c = NULL;
    const uint64_t *cand = gwix_query(GWIX_ALL, 0, a, b);
    for (int i = vksx_next(cand, g_ngw, 0); i >= 0; i = vksx_next(cand, g_ngw, i + 1)) {
        gw_t *w = &g_gw[i];
        if (landed(w)) continue;
        if (w->hi <= a || w->lo >= b) continue;
        if (w->kind == GW_OPAQUE) { if (w->seq - 1 < cap) cap = w->seq - 1; continue; }
        if (!c) { c = malloc(n); memcpy(c, mem + a, n); }
        uint64_t lo = w->lo > a ? w->lo : a, hi = w->hi < b ? w->hi : b;
        if (w->kind == GW_FILL) { for (uint64_t k = lo; k < hi; k++) { uint32_t v = w->value; c[k - a] = ((const uint8_t *)&v)[(k - w->lo) & 3]; } }
        else if (w->kind == GW_UPDATE) memcpy(c + (lo - a), w->data + (lo - w->lo), hi - lo);
        else {
            const uint64_t *before = gwix_query(GWIX_ALL, 1, w->src + (lo - w->lo), w->src + (hi - w->lo));
            for (int j = vksx_next(before, i, 0); j >= 0; j = vksx_next(before, i, j + 1)) { const gw_t *x = &g_gw[j]; if (!landed(x) && x->lo < w->src + (hi - w->lo) && x->hi > w->src + (lo - w->lo)) { if (w->seq - 1 < cap) cap = w->seq - 1; break; } }
            if (gw_src_overwritten(i, w->src + (lo - w->lo), hi - lo)) { if (w->seq - 1 < cap) cap = w->seq - 1; continue; }
            memmove(c + (lo - a), mem + w->src + (lo - w->lo), hi - lo);
        }
    }
    *seen = cap; return c;
}
static int since_new(uint64_t a, uint64_t n, uint64_t seq) {
    int r = 0;
    const uint64_t *cand = gwix_query(GWIX_ALL, 0, a, a + n);
    for (int i = vksx_prev(cand, g_ngw - 1); i >= 0 && !r; i = vksx_prev(cand, i - 1)) { if (g_gw[i].seq <= seq) break; r = g_gw[i].lo < a + n && a < g_gw[i].hi; }
    return r;
}
static int tbuf_new(uint64_t a, uint64_t n) {
    int r = 0;
    const uint64_t *cand = gwix_query(GWIX_TB, 0, a, a + n);
    for (int i = vksx_prev(cand, g_ngw - 1); i >= 0 && !r; i = vksx_prev(cand, i - 1)) r = vka_tbuf_gw_pending(g_gw[i].lo, g_gw[i].hi, g_gw[i].fence, g_gw[i].kind == GW_OPAQUE && g_gw[i].value, a, a + n, done);
    return r;
}

// A range: mostly small (constants, a texel buffer), some up to 64 KiB, a few over the 256 KiB of the cells (the wide list). hot: inside one 64 KiB uniform ring,
// so that hundreds of writes share a few cells and the overlay's newest-first walk stops early
static void span(uint64_t *lo, uint64_t *hi, int hot) {
    uint64_t base = hot ? (1u << 20) + 64 * below(1024) : below(MEM / 2), n;
    switch (hot ? 9 : below(10)) { case 0: n = 1 + below(2u << 20); break; case 1: case 2: case 3: n = 1 + below(64u << 10); break; case 9: n = 64 * (1 + below(16)); break; default: n = 1 + below(512); }
    *lo = base; *hi = base + n < MEM ? base + n : MEM;
}

static void gw_runs(void) {
    for (int i = 0; i < MEM; i++) mem[i] = (uint8_t)(i * 31 + 7);
    long checks = 0, refused = 0, covered_early = 0, accepted_now = 0, mixed = 0;
    for (int round = 0; round < 24; round++) {
        uint64_t fence = 0, parts = 0; done = pdone = 0;
        for (int step = 0; step < 700; step++) {
            uint64_t lo, hi; int hot = round & 1 && below(4) != 0;
            switch (below(20)) {
            case 0: case 1: case 2: case 3: case 4: case 5: case 6: case 7: case 8: case 9: case 10: {
                span(&lo, &hi, hot);
                static const int kinds[] = {GW_COPY, GW_FILL, GW_UPDATE, GW_UPDATE, GW_UPDATE, GW_OPAQUE, GW_OPAQUE};
                int kind = kinds[below(7)]; uint8_t *d = NULL;
                if (kind == GW_UPDATE) { d = malloc(hi - lo); for (uint64_t k = 0; k < hi - lo; k++) d[k] = (uint8_t)rnd(); }
                gw_add(kind, lo, hi - lo, below(MEM - (hi - lo)), kind == GW_OPAQUE ? (uint32_t)below(2) : (uint32_t)rnd(), d);
                free(d);
                break; }
            case 11: case 12: case 13:   // the same range again: an opaque write (maybe now a texel buffer's) or an inline update, coalesced into the newest place
                if (g_ngw) { const gw_t *w = &g_gw[g_ngw - 1 - below(g_ngw < 16 ? g_ngw : 16)];
                    uint64_t l = w->lo, n = w->hi - w->lo; int k = w->kind;
                    if (k == GW_OPAQUE) gw_add(GW_OPAQUE, l, n, 0, (uint32_t)below(2), NULL);
                    else if (k == GW_UPDATE) { uint8_t *d = malloc(n); for (uint64_t j = 0; j < n; j++) d[j] = (uint8_t)rnd(); gw_add(GW_UPDATE, l, n, 0, 0, d); free(d); } }
                break;
            case 14: commit(++fence); break;
            case 15: part(); if (round % 3) { part_seq(++parts); if (!below(3)) { commit(++fence); pdone = parts - below(parts < 3 ? parts : 3); } } break;   // 3DECKER-NX: some parts, and the next submission begins with them done
            case 18: if (!(round % 4) && fence && g_ngw) {   // 3DECKER-NX: a store log of an earlier submission, over a recent write; half the time with every write committed
                const gw_t *w = &g_gw[g_ngw - 1 - below(g_ngw < 16 ? g_ngw : 16)]; lo = w->lo; hi = w->hi; if (below(2)) commit(++fence);
                logged(lo, hi, fence - below(fence < 3 ? fence : 3)); } break;
            case 16: case 17: if (done < fence) done++; if (below(3)) retire(); break;   // 3DECKER-NX: (done before the next prepare drops them)
            default: break;
            }
            for (int q = 0; q < 4; q++) {
                uint64_t a, b; span(&a, &b, hot);
                if (!q && g_ngw) { const gw_t *w = &g_gw[g_ngw - 1 - below(g_ngw < 32 ? g_ngw : 32)]; if (w->hi - w->lo <= 65536) { a = w->lo; b = w->hi; } }   // 3DECKER-NX: where a recent write is
                uint64_t n = b - a;
                // the candidates: every overlapping entry, in range, no position marked twice (a bitset cannot)
                const uint64_t *bits = gwix_query(GWIX_ALL, 0, a, b);
                for (int i = 0; i < g_ngw; i++) if (g_gw[i].lo < b && a < g_gw[i].hi) CHECK(bits[i >> 6] >> (i & 63) & 1, "index lost entry %d", i);
                for (int i = vksx_next(bits, g_ngw, 0), p = -1; i >= 0; p = i, i = vksx_next(bits, g_ngw, i + 1)) CHECK(i > p && i < g_ngw, "walk order");
                uint8_t *o1 = malloc(n), *o2 = malloc(n); memset(o1, 0xAA, n); memset(o2, 0xAA, n);
                // newest first: refused no more often than the oldest-first scan (only where an opaque write or a hazardous copy still shows), with the same bytes
                int r1 = overlay_old(a, n, o1), r2 = overlay_new(a, n, o2);
                CHECK(!r1 || r2, "overlay refused a read the scan knew");
                if (n <= 4096) CHECK(r2 == overlay_ref(a, n), "overlay answer %d, byte map %d", r2, !r2);
                if (r1 && r2) CHECK(!memcmp(o1, o2, n), "overlay bytes differ at %#llx+%#llx", (unsigned long long)a, (unsigned long long)n);
                if (r2) { memset(o1, 0xAA, n); overlay_all(a, n, o1); CHECK(!memcmp(o1, o2, n), "overlay bytes differ from every write applied at %#llx+%#llx", (unsigned long long)a, (unsigned long long)n); }
                covered_early += r2 && g_gwcov.n == 1 && vksx_covers(&g_gwcov, a, b);
                CHECK(overlay_new(a, n, NULL) == r2, "overlay answer without bytes");
                refused += !r2; accepted_now += r2 && !r1;
                free(o1); free(o2);
                // 3DECKER-NX: over the entries no newer one covers: the same answer and the same bytes as over every entry
                { uint8_t *o3 = malloc(n), *o4 = malloc(n); memset(o3, 0xAA, n); memset(o4, 0xAA, n); int r3 = overlay_by(GWIX_ALL, a, n, o3), r4 = overlay_by(GWIX_TOP, a, n, o4);
                  CHECK(r3 == r4 && (!r3 || !memcmp(o3, o4, n)) && overlay_by(GWIX_TOP, a, n, NULL) == r3, "DM_VK_GW_TOP differs at %#llx+%#llx", (unsigned long long)a, (unsigned long long)n); mixed += g_mixed; free(o3); free(o4); }
                uint64_t s1, s2; uint8_t *c1 = content_old(a, n, &s1), *c2 = content_new(a, n, &s2);
                CHECK(s1 == s2 && !c1 == !c2 && (!c1 || !memcmp(c1, c2, n)), "upload content differs");
                free(c1); free(c2);
                uint64_t seq = below(g_gwseq + 1);
                CHECK(since_old(a, n, seq) == since_new(a, n, seq), "gw_since differs");
                CHECK(tbuf_old(a, n) == tbuf_new(a, n), "tbuf_pending differs");
                CHECK(tbuf_old(0, UINT64_MAX) == tbuf_new(0, UINT64_MAX), "tbuf_pending (all of memory) differs");
                checks++;
            }
        }
        for (int i = 0; i < g_ngw; i++) free(g_gw[i].data);
        g_ngw = 0; g_mixed = 0; for (int x = 0; x < GWIX_N; x++) vksx_clear(&g_gwix[x]);
    }
    CHECK(g_again > 100 && mixed > 100, "parts and logs: %ld walks made again, %ld mixed lists", g_again, mixed);   // 3DECKER-NX
    CHECK(checks > 60000 && refused > 1000 && covered_early > 1000 && accepted_now > 100, "too few cases: %ld checks, %ld refused, %ld covered early, %ld known only newest first", checks, refused, covered_early, accepted_now);
    printf("t_android_spanix: %ld lookups both ways (%ld refused, %ld overlays stopped once covered, %ld known only newest first)\n", checks, refused, covered_early, accepted_now);
    // 3DECKER-NX: constants rewritten over and over (Ori and the Will of the Wisps): blocks of 256 bytes, of which each of 1,300 updates writes the first 64 to 256, and an overlay of one block or of 8 KiB after each
    { static uint8_t d[256], o[8192]; done = pdone = 0; long st[2] = {0};
      for (int k = 0; k < 1300; k++) {
          d[0] = (uint8_t)k; gw_add(GW_UPDATE, 0x10000 + 256 * below(40), 64 * (1 + below(4)), 0, 0, d); uint64_t at = 0x10000 + 256 * below(40), sz = below(2) ? 256 : 8192;
          for (int top = 0; top < 2; top++) { g_steps = 0; overlay_by(top ? GWIX_TOP : GWIX_ALL, at, sz, o); st[top] += g_steps; } }
      printf("t_android_spanix: constants rewritten: %ld entries walked, %ld with DM_VK_GW_TOP\n", st[0], st[1]); CHECK(st[1] * 5 < st[0], "walks stay short"); }
    for (int i = 0; i < g_ngw; i++) free(g_gw[i].data);
    g_ngw = 0;
    for (int x = 0; x < GWIX_N; x++) vksx_free(&g_gwix[x]);
    free(g_gw); free(g_gwbits[0]); free(g_gwbits[1]); free(g_gwcov.r);
}

// A sparse index (a few spans of many positions) asked for ranges wider than its cells, all of memory among them: every overlapping position is marked, and not
// every position (it walks its cells, not the range)
static void sparse_wide(void) {
    enum { N = 2000 }; static uint64_t L[N], H[N]; uint64_t bits[(N + 63) / 64];
    for (int round = 0; round < 2000; round++) {
        vksx ix = {.shift = 12, .max_cells = 64};
        int n = 1 + (int)below(N), held = 0;
        for (int j = 0; j < n; j++) { span(&L[j], &H[j], 0); if (!below(100)) { vksx_insert(&ix, (uint32_t)j, L[j], H[j]); held++; } else L[j] = H[j] = 0; }
        uint64_t a = below(MEM), b = below(4) ? a + 1 + below(MEM) : UINT64_MAX;
        vksx_query(&ix, a, b, (uint32_t)n, bits);
        int marked = 0; for (int j = 0; j < n; j++) marked += (int)(bits[j >> 6] >> (j & 63) & 1);
        for (int j = 0; j < n; j++) if (H[j] && L[j] < b && a < H[j]) CHECK(bits[j >> 6] >> (j & 63) & 1, "sparse index lost %d", j);
        CHECK(marked <= held || marked == n, "sparse lookup marked %d of %d, %d held", marked, n, held);
        if (4 * 64 * held < n) CHECK(marked <= held, "a sparse index marked every position");   // (a span is counted once for each of its cells, up to 64)
        vksx_free(&ix);
    }
}

// The covered ranges against a byte map
static void cover(void) {
    enum { S = 512 }; static uint8_t m[S];
    for (int round = 0; round < 20000; round++) {
        vksx_cover c = {0}; memset(m, 0, S);
        for (int k = 0, nk = 1 + (int)below(12); k < nk; k++) {
            uint64_t lo = below(S), hi = lo + 1 + below(S - lo);
            CHECK(vksx_cover_add(&c, lo, hi), "cover_add");
            memset(m + lo, 1, hi - lo);
            for (uint32_t i = 0; i < c.n; i++) CHECK(c.r[i][0] < c.r[i][1] && (!i || c.r[i - 1][1] < c.r[i][0]), "ranges not sorted, disjoint and merged");
            for (int x = 0; x < S; x++) { int in = 0; for (uint32_t i = 0; i < c.n; i++) in |= (uint64_t)x >= c.r[i][0] && (uint64_t)x < c.r[i][1]; CHECK(in == m[x], "byte %d", x); }
            uint64_t a = below(S), b = a + 1 + below(S - a); int all = 1; for (uint64_t x = a; x < b; x++) all &= m[x];
            CHECK(vksx_covers(&c, a, b) == all, "covers [%llu, %llu)", (unsigned long long)a, (unsigned long long)b);
            uint8_t seen[S] = {0}; int pieces = 0;
            for (uint64_t p = a, q; vksx_uncovered(&c, &p, b, &q); p = q) { CHECK(a <= p && p < q && q <= b && pieces++ < S, "piece [%llu, %llu)", (unsigned long long)p, (unsigned long long)q); if (pieces > S) break; memset(seen + p, 1, q - p); }
            for (uint64_t x = a; x < b; x++) CHECK(seen[x] == !m[x], "uncovered byte %llu", (unsigned long long)x);
        }
        free(c.r);
    }
}

int main(void) {
    gw_runs();
    sparse_wide();
    cover();
    if (fails) { printf("t_android_spanix: %d failures\n", fails); return 1; }
    printf("t_android_spanix: ok\n");
    return 0;
}
