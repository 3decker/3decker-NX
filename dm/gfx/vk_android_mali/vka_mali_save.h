// 3DECKER-NX: savings of MaliPeanutGPT-G720's Opt1-Opt3 on what the replay repeats, each off by default (vka_draw.c, vka_tex.c). MIT, Copyright (c) 2026 seedds and Swap2-Native
// contributors (NOTICE). No Vulkan here: dm/host/tests/t_android_mali_save.c
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
// DM_VK_MALI_LOCAL_UBO: the uniform buffers bound in this submission. In the copy mode each bind copies the buffer again; a bind of the exact range found here takes the first one's
// place. An entry holds only while nothing that decides those bytes moved: the submission, the GPU writes (gw), the copies let go (iv), the pools (seg), the inline updates (ub).
// DM_VK_MALI_UBO_WAY2: a second place for a range whose slot another one has
enum { VKUL_SLOTS = 512 };
typedef struct { uint64_t addr, size, sub, gw; uint32_t iv, seg, ub; } vkul_key;
typedef struct { vkul_key k; uint64_t v[3]; int valid; } vkul_ent;
typedef struct { vkul_ent e[2][VKUL_SLOTS]; uint64_t looks, hits, hits2; } vkul_tab;
static inline uint32_t vkul_slot(uint64_t addr, uint64_t size) { return (uint32_t)((((addr >> 4) ^ (size << 20)) * 0x9e3779b97f4a7c15ull) >> 55); }
static inline int vkul_same(const vkul_ent *e, const vkul_key *k) {
    return e->valid && e->k.addr == k->addr && e->k.size == k->size && e->k.sub == k->sub && e->k.gw == k->gw && e->k.iv == k->iv && e->k.seg == k->seg && e->k.ub == k->ub;
}
static inline const uint64_t *vkul_find(vkul_tab *t, const vkul_key *k, int two) {   // the kept descriptor, or NULL
    uint32_t s = vkul_slot(k->addr, k->size); t->looks++;
    for (int w = 0; w <= !!two; w++) if (vkul_same(&t->e[w][s], k)) { t->hits++; t->hits2 += w; return t->e[w][s].v; }
    return NULL;
}
// k: as read before the copy was made, so a write that came meanwhile leaves an entry that is not found
static inline void vkul_put(vkul_tab *t, const vkul_key *k, int two, uint64_t v0, uint64_t v1, uint64_t v2) {
    uint32_t s = vkul_slot(k->addr, k->size); vkul_ent *a = &t->e[0][s];
    if (two && a->valid && a->k.sub == k->sub && (a->k.addr != k->addr || a->k.size != k->size)) t->e[1][s] = *a;   // the range that was here moves over; it may still be bound again
    *a = (vkul_ent){*k, {v0, v1, v2}, 1};
}
// DM_VK_MALI_SET_REUSE: the last descriptor set written for a draw, bound again by a draw whose writes are the same word for word, instead of a new one allocated and written
// (a driver without push descriptors). The sets go with their pool at the submission's start. After VKDR_LOOK looks with under 1 in 20 found, off for VKDR_PAUSE submissions
enum { VKDR_MAX = 32, VKDR_LOOK = 4096, VKDR_PAUSE = 2048 };
typedef struct { uint64_t w[5]; } vkdr_w;   // binding and array element, type, three words of the descriptor
typedef struct { vkdr_w key[VKDR_MAX]; uint64_t layout, set; uint32_t n, looks, hits, pause; int on; uint64_t all, found; } vkdr;
static inline void vkdr_begin(vkdr *m, int on) {
    m->set = 0; m->n = 0;
    if (m->looks >= VKDR_LOOK) { if (m->hits * 20 < m->looks) m->pause = VKDR_PAUSE; m->looks = m->hits = 0; }
    m->on = on && !m->pause; if (m->pause) m->pause--;
}
static inline uint64_t vkdr_find(vkdr *m, uint64_t layout, uint32_t n, const vkdr_w *w) {   // the set, or 0: the caller writes one and gives it to vkdr_put
    m->looks++; m->all++;
    if (!m->set || m->layout != layout || m->n != n || memcmp(m->key, w, n * sizeof *w)) return 0;
    m->hits++; m->found++; return m->set;
}
static inline void vkdr_put(vkdr *m, uint64_t layout, uint32_t n, const vkdr_w *w, uint64_t set) { memcpy(m->key, w, n * sizeof *w); m->layout = layout; m->n = n; m->set = set; }
// DM_VK_MALI_BC_REUSE: one buffer for all the levels and layers of an upload, made larger only when a piece needs it. NULL: no memory (*buf stays the caller's to free)
static inline uint8_t *vkbr_take(uint8_t **buf, size_t *cap, size_t n) {
    if (*buf && n <= *cap) return *buf;
    free(*buf); *buf = malloc(n); *cap = *buf ? n : 0; return *buf;
}
// DM_VK_MALI_BC4_SET: the blocks and the texels of a decode lie inside what is bound (8 bytes a block, 4 a texel)
static inline int vkb4_fits(uint32_t w, uint32_t h, uint32_t layers, uint32_t bx, uint32_t by, uint64_t in, uint64_t out, uint64_t max) {
    return w && h && layers && bx >= (w + 3) / 4 && by >= (h + 3) / 4 && (uint64_t)bx * by * 8 * layers <= in && (uint64_t)w * h * 4 * layers <= out && in <= max && out <= max;
}
