// 3DECKER-NX: the pool memory given back last, for the lines of a GPU hang: a fault address inside one of these is work that read memory already freed. Pure (tests:
// dm/tools/tests/test_mali_hang_lines.py); the caller holds a lock
#pragma once
#include <stdint.h>
enum { VKFR_N = 256 };
typedef struct { uint64_t bda, size, guest, fence, t_ns, id; int freed; } vkfr_ent;   // fence: the last one reserved at the give-back; freed: the Vulkan memory is gone, not only given back
typedef struct { vkfr_ent e[VKFR_N]; uint64_t n; } vkfr_ring;
static inline uint64_t vkfr_add(vkfr_ring *r, uint64_t bda, uint64_t size, uint64_t guest, uint64_t fence, uint64_t t_ns) {
    uint64_t id = ++r->n; r->e[(id - 1) % VKFR_N] = (vkfr_ent){bda, size, guest, fence, t_ns, id, 0}; return id;
}
static inline void vkfr_done(vkfr_ring *r, uint64_t id) { if (id && r->e[(id - 1) % VKFR_N].id == id) r->e[(id - 1) % VKFR_N].freed = 1; }
// The latest one whose device addresses held va (an address is handed out again after a free), or NULL
static inline const vkfr_ent *vkfr_find(const vkfr_ring *r, uint64_t va) {
    for (uint64_t k = r->n; k > 0 && r->n - k < VKFR_N; k--) { const vkfr_ent *e = &r->e[(k - 1) % VKFR_N]; if (e->bda && va >= e->bda && va - e->bda < e->size) return e; }
    return 0;
}
