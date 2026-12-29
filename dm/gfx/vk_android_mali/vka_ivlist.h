// 3DECKER-NX: the copy mode's list of guest ranges already copied into the GPU's buffers (vka_mem.c vka_mali_sync_ro), apart from the engine so the host test runs it.
// The invalidation by binary search is from MaliPeanutGPT 8f398251 (MIT, Copyright (c) 2026 seedds and Swap2-Native contributors). Sorted by address, disjoint; the
// caller holds the list's lock. No Android or Vulkan here
#pragma once
#include <stdint.h>
#include <string.h>

#ifndef VKIV_MAX
#define VKIV_MAX 4096
#endif
typedef struct {
    uint64_t lo;
    uint64_t hi;
    uint64_t stamp;
    uint64_t vgen;
    const void *span;
    uint8_t is_vpool;
} vkiv_t;
typedef struct { vkiv_t v[VKIV_MAX]; int n; int vp, vp0; } vkiv_list;   // vp: its virtual-pool ranges; vp0: those of them without a stamp

static inline void vkiv_count(vkiv_list *t) {   // the counts again, after a caller changed the list itself
    t->vp = t->vp0 = 0;
    for (int i = 0; i < t->n; i++) if (t->v[i].is_vpool) { t->vp++; if (!t->v[i].stamp) t->vp0++; }
}
// [addr, end) leaves the list, every range looked at. keep_vp: virtual-pool ranges with a stamp outlive an invalidation elsewhere, the others always go
static inline void vkiv_cut_all(vkiv_list *t, uint64_t addr, uint64_t end, int keep_vp) {
    int out = 0;
    for (int i = 0; i < t->n; i++) {
        vkiv_t iv = t->v[i];
        if (iv.is_vpool && (!keep_vp || !iv.stamp)) continue;
        if (iv.hi <= addr || iv.lo >= end) { t->v[out++] = iv; continue; }
        if (iv.lo < addr && iv.hi > end) {
            t->v[out++] = (vkiv_t){iv.lo, addr, iv.stamp, iv.vgen, iv.span, 0};
            if (out <= i) {
                t->v[out++] = (vkiv_t){end, iv.hi, iv.stamp, iv.vgen, iv.span, 0};
            } else if (t->n < VKIV_MAX) {
                if (i + 1 < t->n) memmove(&t->v[i + 2], &t->v[i + 1], (size_t)(t->n - (i + 1)) * sizeof *t->v);
                t->n++;
                t->v[out++] = (vkiv_t){end, iv.hi, iv.stamp, iv.vgen, iv.span, 0};
                i++;
            }
        } else if (iv.lo < addr) t->v[out++] = (vkiv_t){iv.lo, addr, iv.stamp, iv.vgen, iv.span, 0};
        else if (iv.hi > end) t->v[out++] = (vkiv_t){end, iv.hi, iv.stamp, iv.vgen, iv.span, 0};
    }
    t->n = out;
    vkiv_count(t);
}
// The same list as vkiv_cut_all leaves, reached by a binary search: only the ranges [addr, end) touches are looked at. When a virtual-pool range has to go wherever it
// lies, every range is looked at as before
static inline void vkiv_cut(vkiv_list *t, uint64_t addr, uint64_t end, int keep_vp) {
    if (t->vp0 || (!keep_vp && t->vp)) { vkiv_cut_all(t, addr, end, keep_vp); return; }
    int l = 0, r = t->n;
    while (l < r) { int m = l + (r - l) / 2; if (t->v[m].hi <= addr) l = m + 1; else r = m; }
    for (r = l; r < t->n && t->v[r].lo < end; r++) if (t->v[r].is_vpool) t->vp--;   // (its pieces are kept as plain ranges, as above)
    if (l == r) return;
    vkiv_t a = t->v[l], b = t->v[r - 1], rep[2]; int k = 0;
    if (a.lo < addr) rep[k++] = (vkiv_t){a.lo, addr, a.stamp, a.vgen, a.span, 0};
    if (b.hi > end && !(k && r - l == 1 && t->n >= VKIV_MAX)) rep[k++] = (vkiv_t){end, b.hi, b.stamp, b.vgen, b.span, 0};   // (no room for a range cut in two: its end is dropped, as above)
    if (k != r - l && r < t->n) memmove(&t->v[l + k], &t->v[r], (size_t)(t->n - r) * sizeof *t->v);
    memcpy(&t->v[l], rep, (size_t)k * sizeof *rep);
    t->n += k - (r - l);
}
// [lo, hi) joins the list, merged with the ranges it meets. 1 = the list was full and starts again with this range. apart: a range with a stamp stays
// apart from one it only touches (merged, a write of the game to one of the two took the other from the list too)
static inline int vkiv_add(vkiv_list *t, uint64_t lo, uint64_t hi, uint64_t stamp, uint64_t vgen, const void *span, uint8_t is_vpool, int apart) {
    int l = 0, r = t->n;
    while (l < r) {
        int m = (l + r) / 2;
        if (t->v[m].hi < lo || (t->v[m].hi == lo && (t->v[m].is_vpool != is_vpool || (apart && (t->v[m].stamp || stamp))))) l = m + 1;
        else r = m;
    }
    int first = l, last = first, full = 0;
    uint64_t mlo = lo, mhi = hi, mstamp = stamp, mvgen = vgen;
    const void *mspan = span;
    while (last < t->n) {
        vkiv_t iv = t->v[last];
        if (iv.lo > mhi || (iv.lo == mhi && (iv.is_vpool != is_vpool || (apart && (iv.stamp || mstamp))))) break;
        if (iv.is_vpool != is_vpool) {
            /* Keep disjoint when vpool vs physical flag differs by trimming/splitting */
            if (iv.lo < mlo) mlo = iv.lo;
            if (iv.hi > mhi) mhi = iv.hi;
            is_vpool |= iv.is_vpool;
            mstamp = 0; mvgen = 0; mspan = NULL;
            last++;
            continue;
        }
        if (iv.lo < mlo) mlo = iv.lo;
        if (iv.hi > mhi) mhi = iv.hi;
        if (iv.lo < lo || iv.hi > hi) {
            if (!mstamp || !iv.stamp) { mstamp = 0; mvgen = 0; mspan = NULL; }
            else {
                if (iv.stamp < mstamp) mstamp = iv.stamp;
                if (iv.vgen < mvgen) mvgen = iv.vgen;
                if (iv.span != mspan) mspan = NULL;
            }
        }
        last++;
    }
    int delta = 1 - (last - first);
    if (t->n + delta > VKIV_MAX) { full = 1; t->n = 0; t->vp = t->vp0 = 0; first = 0; last = 0; delta = 1; }
    for (int i = first; i < last; i++) if (t->v[i].is_vpool) { t->vp--; if (!t->v[i].stamp) t->vp0--; }
    if (delta != 0 && last < t->n) memmove(&t->v[first + 1], &t->v[last], (size_t)(t->n - last) * sizeof *t->v);
    t->v[first] = (vkiv_t){mlo, mhi, mstamp, mvgen, mspan, is_vpool};
    if (is_vpool) { t->vp++; if (!mstamp) t->vp0++; }
    t->n += delta;
    return full;
}
