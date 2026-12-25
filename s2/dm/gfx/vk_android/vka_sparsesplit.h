// 3DECKER-NX: a sparse bind batch in pieces (vka_sparse.c vks_queue_locked; DM_VK_SPARSE_SPLIT), free of Vulkan so the unit test (dm/host/tests/t_android_sparsesplit.c)
// runs the same code.
// Why: Mesa's KGSL backend turns the binds of one image in one vkQueueBindSparse into one ioctl, and Qualcomm's kernel driver allocates an array of 32 bytes a range for it
// with __GFP_NORETRY ("a very large request quietly fails", kgsl_vbo.c kgsl_sharedmem_create_bind_op). A 64 KiB tile is several ranges (one for each run of 4 KiB pieces of
// its rows, up to 16), so 1,024 tiles ask for up to 512 KiB at once. Any error of that ioctl is a lost device in Mesa (tu_knl_kgsl.cc kgsl_queue_submit). Smaller pieces ask
// for less at once, and the free memory is looked at before each. That this allocation is what failed is read from the sources, not measured.
// Order: the binds keep their order over the pieces. Piece i waits for timeline value pre + i and signals pre + i + 1; pre is the value everything submitted before
// signals, and every later submission waits for the last piece's value, so no GPU work runs between two pieces that could see a part of the batch
#ifndef VKA_SPARSESPLIT_H
#define VKA_SPARSESPLIT_H
#include <stdint.h>
#include <string.h>

enum { VKSS_BUF, VKSS_OPQ, VKSS_IMG, VKSS_KINDS };   // the three arrays of a batch, in the order a piece takes from them
typedef struct { uint32_t at[VKSS_KINDS], n[VKSS_KINDS]; } vkss_piece;   // [at, at + n) of each array

// The piece after the first `done` binds of the three arrays (total long) laid end to end, at most max binds (0: all of them). Its number of binds; 0 = none left
static inline uint32_t vkss_next(const uint32_t total[VKSS_KINDS], uint32_t done, uint32_t max, vkss_piece *p) {
    uint32_t got = 0, base = 0;
    for (int k = 0; k < VKSS_KINDS; k++) {
        uint32_t skip = done > base ? done - base : 0; if (skip > total[k]) skip = total[k];
        uint32_t n = total[k] - skip; if (max && n > max - got) n = max - got;
        p->at[k] = skip; p->n[k] = n; got += n; base += total[k];
    }
    return got;
}
// The first n of *count elements of sz bytes leave the array (their piece is on the queue); the rest keep their order for the next submission
static inline void vkss_drop(void *a, uint32_t *count, uint32_t n, size_t sz) {
    if (!n) return;
    memmove(a, (char *)a + (size_t)n * sz, (size_t)(*count - n) * sz); *count -= n;
}
#endif
