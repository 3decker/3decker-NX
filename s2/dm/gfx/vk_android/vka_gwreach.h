// 3DECKER-NX: the live images by storage address, for the GPU writes that are done (vka_tex.c vka_tex_prepare): which images' storage a write reaches. Each entry holds the image's
// range and the furthest end among it and the entries before it, so a search stops where nothing earlier reaches the write. Before, the search went back by the size of the largest
// image, found by reading every live image (thousands, two or three cache lines each) at each submission with a done write. Header only: dm/host/tests/t_android_gwreach.c
#ifndef VKA_GWREACH_H
#define VKA_GWREACH_H
#include <stdint.h>
#include <stdlib.h>
typedef struct { uint64_t a, b, reach; void *im; } vkgr_ent;   // [a, b): the storage; reach: the largest b so far
static int vkgr_cmp(const void *x, const void *y) { uint64_t a = ((const vkgr_ent *)x)->a, b = ((const vkgr_ent *)y)->a; return a < b ? -1 : a > b; }
// a, b and im given: sorted, and the reaches
static inline void vkgr_order(vkgr_ent *e, int n) {
    if (n > 1) qsort(e, (size_t)n, sizeof *e, vkgr_cmp);
    uint64_t r = 0;
    for (int i = 0; i < n; i++) { if (e[i].b > r) r = e[i].b; e[i].reach = r; }
}
// The next entry below j whose range goes past lo, -1: none
static inline int vkgr_next(const vkgr_ent *e, int j, uint64_t lo) {
    while (--j >= 0 && e[j].reach > lo) if (e[j].b > lo) return j;
    return -1;
}
// The last entry whose range meets [lo, hi), -1: none. Then vkgr_next(e, j, lo) for the others
static inline int vkgr_last(const vkgr_ent *e, int n, uint64_t lo, uint64_t hi) {
    int l = 0, h = n;   // the first entry starting at or after hi
    while (l < h) { int m = (l + h) / 2; if (e[m].a < hi) l = m + 1; else h = m; }
    return vkgr_next(e, l, lo);
}
#endif
