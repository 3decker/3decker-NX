// 3DECKER-NX: small buffer copies kept in the open render pass (DM_VK_B2B_DEFER) and the shadows of vertex and index buffers they need (DM_VK_UB_VB_SHADOW), pure C with no
// Vulkan dependency. After Peanuts #3178 (GPL-3.0), which has neither of the two tables below. Used by dm/gfx/vk_android/vka_draw.c (vka_rp_b2b_defer, ub_hazard) and checked
// by dm/host/tests/t_android_b2bdefer.c.
#pragma once
#include <stdint.h>
#include <string.h>
#include "vka_ub_defer.h"

// Writes into guest memory that the pending list (vka_tex.c g_gw) does not know: stores through raw global memory (anywhere), transform feedback captures, textures copied
// back into their storage, a counter report's record. A copy whose source is read when it is recorded would take the bytes from before such a write. A range stays until its
// submission is done; more than fit become one range over everything
enum { VKA_UNK_N = 64, VKA_UNK_GAP = 4096 };
typedef struct { int n; struct { uint64_t lo, hi, fence; } r[VKA_UNK_N]; } vka_unk;
static inline void vka_unk_note(vka_unk *u, uint64_t lo, uint64_t n, uint64_t fence, uint64_t done) {
    if (!n) return;
    uint64_t hi = n <= UINT64_MAX - lo ? lo + n : UINT64_MAX;
    int k = 0;
    for (int i = 0; i < u->n; i++) if (u->r[i].fence > done) u->r[k++] = u->r[i];
    u->n = k;
    for (int i = 0; i < k; i++) {   // near one already there (counter records a few bytes apart): that one grows
        uint64_t a = u->r[i].lo > VKA_UNK_GAP ? u->r[i].lo - VKA_UNK_GAP : 0, b = u->r[i].hi < UINT64_MAX - VKA_UNK_GAP ? u->r[i].hi + VKA_UNK_GAP : UINT64_MAX;
        if (lo > b || hi < a) continue;
        if (lo < u->r[i].lo) u->r[i].lo = lo;
        if (hi > u->r[i].hi) u->r[i].hi = hi;
        if (fence > u->r[i].fence) u->r[i].fence = fence;
        return;
    }
    if (k == VKA_UNK_N) {
        for (int i = 0; i < k; i++) if (u->r[i].fence > fence) fence = u->r[i].fence;
        lo = 0; hi = UINT64_MAX; k = 0;
    }
    u->r[k].lo = lo; u->r[k].hi = hi; u->r[k].fence = fence; u->n = k + 1;
}
static inline int vka_unk_hit(const vka_unk *u, uint64_t lo, uint64_t n, uint64_t done) {
    uint64_t hi = n <= UINT64_MAX - lo ? lo + n : UINT64_MAX;
    for (int i = 0; i < u->n; i++) if (u->r[i].fence > done && u->r[i].lo < hi && lo < u->r[i].hi) return 1;
    return 0;
}

// The shadows of vertex and index buffers made while updates are deferred, by their exact range: one is used again while no update since touched the range, no other write
// was recorded (`other`) and the queue was not flushed. Their own table, not vka_ub_defer.h's: a uniform buffer's shadow lies at another alignment
enum { VKA_VSH_N = 16 };
typedef struct { int next; struct { uint64_t addr, size, seq, other, epoch; } m[VKA_VSH_N]; } vka_vsh;   // epoch: 1 + the queue's, 0 = empty
static inline int vka_vsh_find(const vka_vsh *v, const vka_ub_q *q, uint64_t addr, uint64_t size, uint64_t other) {
    for (int i = 0; i < VKA_VSH_N; i++)
        if (v->m[i].epoch == q->m_epoch + 1 && v->m[i].addr == addr && v->m[i].size == size && v->m[i].other == other && !vka_ub_touched_since(q, v->m[i].seq, addr, size)) return i;
    return -1;
}
static inline int vka_vsh_put(vka_vsh *v, const vka_ub_q *q, uint64_t addr, uint64_t size, uint64_t other) {
    int i = v->next; v->next = (i + 1) % VKA_VSH_N;
    v->m[i].addr = addr; v->m[i].size = size; v->m[i].seq = q->seq; v->m[i].other = other; v->m[i].epoch = q->m_epoch + 1;
    return i;
}
