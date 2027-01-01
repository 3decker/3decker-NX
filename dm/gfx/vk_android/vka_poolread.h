// 3DECKER-NX: after peanuts-native #3845 (patches 0002 and 0003) by ayahak2, GPL-3.0-or-later: which texture IDs shaders read through the texture pool, by their texture's serial (vka_tex.c pfb_hit, pfb_slots_now). A texture made again after an eviction writes
// the slots of those IDs at once; the registry (over 100,000 IDs in DOOM Eternal) is too large to walk for each image. A fixed table: a set of VKPR_WAYS entries per hash of
// the serial, the oldest replaced when it is full, so an ID can be forgotten (its slot is then written a frame later, as without the table) but never wrong: the caller checks the
// registry. Pure C, no Vulkan: dm/host/tests/t_android_poolread.c. The caller holds the registry lock
#ifndef VKA_POOLREAD_H
#define VKA_POOLREAD_H
#include <stdint.h>

enum { VKPR_SETS = 1 << 13, VKPR_WAYS = 8 };
typedef struct { uint64_t serial; int id; } vkpr_ent;
typedef struct { vkpr_ent e[VKPR_SETS][VKPR_WAYS]; uint8_t next[VKPR_SETS]; } vkpr;

static inline uint32_t vkpr_set(uint64_t serial) { return (uint32_t)((serial * 0x9E3779B97F4A7C15ull) >> 51); }   // (64 - 13 bits)
// ID id, registered with the texture serial, was read through the pool
static inline void vkpr_add(vkpr *t, uint64_t serial, int id) {
    if (!serial || id <= 0) return;
    uint32_t s = vkpr_set(serial); vkpr_ent *w = t->e[s];
    for (int i = 0; i < VKPR_WAYS; i++) if (w[i].serial == serial && w[i].id == id) return;
    for (int i = 0; i < VKPR_WAYS; i++) if (!w[i].serial) { w[i] = (vkpr_ent){serial, id}; return; }
    w[t->next[s]] = (vkpr_ent){serial, id}; t->next[s] = (uint8_t)((t->next[s] + 1) % VKPR_WAYS);
}
// The IDs of serial read through the pool so far (at most VKPR_WAYS): their count
static inline int vkpr_ids(const vkpr *t, uint64_t serial, int out[VKPR_WAYS]) {
    int n = 0; if (!serial) return 0;
    const vkpr_ent *w = t->e[vkpr_set(serial)];
    for (int i = 0; i < VKPR_WAYS; i++) if (w[i].serial == serial) out[n++] = w[i].id;
    return n;
}
// The same from a second table, after the n already in out (n <= VKPR_WAYS, out holds 2 * VKPR_WAYS), each ID once: the count of all
static inline int vkpr_ids_more(const vkpr *t, uint64_t serial, int *out, int n) {
    int b[VKPR_WAYS], m = vkpr_ids(t, serial, b), n0 = n;
    for (int i = 0; i < m; i++) { int j = 0; while (j < n0 && out[j] != b[i]) j++; if (j == n0) out[n++] = b[i]; }
    return n;
}
#endif
