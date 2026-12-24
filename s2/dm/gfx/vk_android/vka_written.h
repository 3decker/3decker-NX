// What a GPU write into a virtual pool's range [addr, addr + n) touches: the physical ranges behind it, found in one walk of the page table's runs (vka_mem.c vka_buffer_written,
// DM_VK_WRITTEN_RUNS), and the queue of GPU writes they join (vka_tex.c gw_add). No Vulkan, so that it can be tested alone (dm/host/tests/t_android_written.c)
#ifndef VKA_WRITTEN_H
#define VKA_WRITTEN_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct { uint64_t lo, hi; } vkwr_rng;
typedef struct { vkwr_rng *r; int n, cap, lost, miss; } vkwr_list;   // lost: no memory for the list; miss: some mapped bytes have no memory the GPU can use yet
static inline void vkwr_add(vkwr_list *l, uint64_t lo, uint64_t hi) {   // (one that follows on from the last grows it)
    if (l->n && l->r[l->n - 1].hi == lo) { l->r[l->n - 1].hi = hi; return; }
    if (l->n == l->cap) { int c = l->cap ? 2 * l->cap : 16; vkwr_rng *r = (vkwr_rng *)realloc(l->r, (size_t)c * sizeof *r); if (!r) { l->lost = 1; return; } l->r = r; l->cap = c; }
    l->r[l->n++] = (vkwr_rng){lo, hi};
}
typedef uint64_t (*vkwr_seg)(uint64_t p, uint64_t n, int *placed);   // how many of the n bytes at p are in one placed segment, or (placed 0) before the next one: at least 1
typedef int (*vkwr_runs)(uint64_t lo, uint64_t hi, uint64_t *vlo, uint64_t *vhi, uint64_t *plo, int max);   // nvn_sparse_runs: mapped runs by address, whole pages
typedef void (*vkwr_late)(uint64_t a, uint64_t n);   // mapped, and no memory for the GPU behind it
// The ranges of [addr, addr + n) into l (emptied first). A segment at the address itself goes before the page table, as in vka_buffer_run
static inline void vkwr_build(vkwr_list *l, uint64_t addr, uint64_t n, vkwr_seg seg, vkwr_runs runs, vkwr_late late) {
    enum { MAX = 128 };
    l->n = l->lost = l->miss = 0;
    for (uint64_t v = addr, end = addr + n; v < end;) {
        int placed; uint64_t k = seg(v, end - v, &placed), stop = v + k;
        if (placed) { vkwr_add(l, v, stop); v = stop; continue; }
        while (v < stop) {
            uint64_t a[MAX], b[MAX], p[MAX]; int m = runs(v, stop, a, b, p, MAX);
            for (int i = 0; i < m; i++) {
                uint64_t lo = a[i] < v ? v : a[i], hi = b[i] < stop ? b[i] : stop, q = p[i] + (lo - a[i]);
                while (lo < hi) {
                    uint64_t c = seg(q, hi - lo, &placed);
                    if (placed) vkwr_add(l, q, q + c); else { l->miss = 1; if (late) late(lo, c); }
                    lo += c; q += c;
                }
            }
            v = m == MAX && b[m - 1] < stop ? b[m - 1] : stop;
        }
    }
}

// GPU writes into guest memory, in recording order (vka_tex.c "GPU writes into guest memory")
enum { GW_COPY, GW_FILL, GW_UPDATE, GW_OPAQUE };
typedef struct { uint64_t lo, hi, src, seq, fence; uint32_t kind, value; uint8_t *data; } gw_t;
// The same ranges, stored to by a shader once more in this submission: their entries, if they are among the last ones and still together, go to the end with new places in the order (1).
// As for a single range, not past a copy, which may need the earlier store where it was
static inline int vkwr_again(gw_t *q, int nq, const vkwr_rng *r, int n, uint64_t *seq) {
    enum { LOOK = 256 };
    for (int i = nq - 1; i >= 0 && nq - i <= n + LOOK; i--) {
        if (q[i].fence || q[i].kind == GW_COPY) return 0;
        if (i + n > nq || q[i].kind != GW_OPAQUE || q[i].lo != r[0].lo) continue;
        int k = 0; while (k < n && q[i + k].kind == GW_OPAQUE && !q[i + k].value && q[i + k].lo == r[k].lo && q[i + k].hi == r[k].hi) k++;
        if (k < n) continue;
        memmove(&q[i], &q[i + n], (size_t)(nq - i - n) * sizeof *q);
        for (k = 0; k < n; k++) q[nq - n + k] = (gw_t){r[k].lo, r[k].hi, 0, (*seq)++, 0, GW_OPAQUE, 0, NULL};
        return 1;
    }
    return 0;
}
void vka_tex_gw_ranges(const vkwr_rng *r, int n);   // the ranges of one write whose bytes the host does not know, all told at once (vka_tex.c)
#endif
