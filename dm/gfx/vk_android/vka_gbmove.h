// 3DECKER-NX: the atomic give-back's move (vka_mem.c unplace, DM_VK_GIVEBACK_ATOMIC=1), free of Vulkan so the unit test (dm/host/tests/t_android_gbmove.c) runs the
// same code on threads. A give-back puts anonymous pages with a pool's bytes back over its range. The copy path maps fresh read-write zero pages over the range and then
// copies the non-zero pages into them: between the two, another thread reading the range sees zeros (no fault, so the swap's fault hook does not hold it), and a write it
// makes there is overwritten by the copy. Here the bytes are already in pages elsewhere (t, made by the caller): each piece of one protection gets that protection there
// and is moved over the range with one mremap (MREMAP_FIXED). Every page of the range is then either what was there before the move (the hole or the reservation the
// Vulkan free left: a thread that touches it faults and waits in the fault hook) or the final page with its bytes and protection.
// A moved mapping keeps the page offset of where it was made, so it does not merge with its neighbours: each give-back leaves maps of its own (vka_mem.c falls back to
// the copy when the process's map count is high)
#ifndef VKA_GBMOVE_H
#define VKA_GBMOVE_H
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>
#ifndef MREMAP_MAYMOVE
#define MREMAP_MAYMOVE 1
#endif
#ifndef MREMAP_FIXED
#define MREMAP_FIXED 2
#endif

typedef struct { uintptr_t a, b; int prot; } vkgb_piece;
enum { VKGB_RW = PROT_READ | PROT_WRITE };

// The pieces of [lo, hi) from runs of one protection (los, his, prots: n runs in address order, prot < 0 = not mapped, which becomes read-write as the copy path maps
// it); gaps between the runs read-write, neighbours of one protection joined. The number of pieces, 0 = more than max (the caller copies)
static inline int vkgb_pieces(uintptr_t lo, uintptr_t hi, const uintptr_t *los, const uintptr_t *his, const int *prots, int n, size_t stride, vkgb_piece *out, int max) {
    int np = 0; uintptr_t at = lo;
    for (int k = 0; k <= n; k++) {
        const uintptr_t *pl = k < n ? (const uintptr_t *)((const char *)los + (size_t)k * stride) : NULL;
        const uintptr_t *ph = k < n ? (const uintptr_t *)((const char *)his + (size_t)k * stride) : NULL;
        const int *pp = k < n ? (const int *)((const char *)prots + (size_t)k * stride) : NULL;
        uintptr_t a = pl ? *pl : hi, b = ph ? *ph : hi; int pt = pp && *pp >= 0 ? *pp : VKGB_RW;
        if (a < at) a = at;
        if (b > hi) b = hi;
        if (a > hi) a = hi;
        for (int g = 0; g < 2; g++) {
            uintptr_t x = g ? a : at, y = g ? b : a; int p = g ? pt : VKGB_RW;
            if (y <= x) continue;
            if (np && out[np - 1].b == x && out[np - 1].prot == p) { out[np - 1].b = y; continue; }
            if (np == max) return 0;
            out[np].a = x; out[np].b = y; out[np].prot = p; np++;
        }
        if (b > at) at = b;
    }
    return np && out[0].a == lo && out[np - 1].b == hi ? np : 0;
}

// What the move needs from its caller when a piece cannot be moved after others were: map fresh pages at [a, a + n) (0 = done) and set a protection there
typedef struct { int (*map_fixed)(uintptr_t a, size_t n); void (*protect)(uintptr_t a, size_t n, int prot); } vkgb_ops;

// Moves t (the bytes of [lo, lo + n), read-write, one mapping) over the range piece by piece. 1 = all of it is in place (t is gone); 0 = nothing moved (t as it was,
// read-write: the caller copies); 1 with *partial = the piece of that number (from 1) failed to move after others had: it and the rest were mapped and copied (t is gone)
static inline int vkgb_move_in(uint8_t *t, uintptr_t lo, size_t n, const vkgb_piece *pc, int np, const vkgb_ops *ops, int *partial, int *err) {
    *partial = 0;
    for (int i = 0; i < np; i++)
        if (pc[i].prot != VKGB_RW && syscall(__NR_mprotect, t + (pc[i].a - lo), pc[i].b - pc[i].a, pc[i].prot)) {
            *err = errno; syscall(__NR_mprotect, t, n, VKGB_RW); return 0;
        }
    for (int i = 0; i < np; i++) {
        long r = syscall(__NR_mremap, t + (pc[i].a - lo), pc[i].b - pc[i].a, pc[i].b - pc[i].a, MREMAP_MAYMOVE | MREMAP_FIXED, pc[i].a);
        if (r == (long)pc[i].a) continue;
        *err = errno;
        if (!i) { syscall(__NR_mprotect, t, n, VKGB_RW); return 0; }
        *partial = i + 1;
        for (; i < np; i++) {   // (t's pieces from i on are still where they were)
            size_t m = pc[i].b - pc[i].a; uint8_t *src = t + (pc[i].a - lo);
            syscall(__NR_mprotect, src, m, PROT_READ);
            if (!ops->map_fixed(pc[i].a, m)) { memcpy((void *)pc[i].a, src, m); if (pc[i].prot != VKGB_RW) ops->protect(pc[i].a, m, pc[i].prot); }
            syscall(__NR_munmap, src, m);
        }
        return 1;
    }
    return 1;
}
#endif
