// The shader parts loaded ahead of their first draw (DM_VK_PARTS, vka_pso.c la_one), oldest first when memory runs short. A part given back is in the store.
// Only parts loaded ahead are in here, never one compiled in play. One owner (vk-pslib). Tested by dm/host/tests/t_android_partslive.c
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { VKPL_BUCKETS = 4096 };
typedef struct vkpl_part { struct vkpl_part *chain, *older, *newer; void *lib, *key; uint64_t h, t; int kind; uint32_t raw; } vkpl_part;   // key, h: the caller's map entry; t: last named by a new program; raw: its bytes in the budget
typedef struct { vkpl_part *b[VKPL_BUCKETS], *oldest, *newest; uint32_t n; int trim; uint64_t next_read, avail; } vkpl_state;

// Loading and giving back share vk-pslib's reading. Below the loading reserve nothing more is loaded ahead; only below three quarters of it do the oldest go back, until
// there is room again: with one limit for both, the parts just loaded for an area would go back as the game arrives there.
// 128 MiB is well over one sweep (256 parts of about 29 KiB). An unknown reading keeps the fixed count and does not stop loading.
static inline int vkpl_memory(vkpl_state *s, uint64_t now_ns, uint32_t reserve, uint64_t (*read_mb)(void)) {
    if (now_ns >= s->next_read) {
        s->next_read = now_ns + 1000000000ull;
        s->avail = read_mb();
        if (s->avail) s->trim = s->avail < (reserve ? reserve : 2048) * 3ull / 4 + (s->trim ? 128 : 0);
    }
    return s->avail && s->avail < reserve;
}
// full: the loaded parts are near the most that may be loaded ahead. All kept, they would reach it in a long session, and no new area would be loaded ahead any more
static inline int vkpl_keep(const vkpl_state *s, double setting, int full) {
    if (!isnan(setting)) return (int)setting;   // including an explicit 2048
    return !s->avail || s->trim || full ? 2048 : -1;
}

static inline vkpl_part **vkpl_slot(vkpl_state *s, const void *lib) {   // lib's link in its chain (to NULL: not there)
    vkpl_part **p = &s->b[((uint64_t)(uintptr_t)lib * 0x9E3779B97F4A7C15ull) >> 52];
    while (*p && (*p)->lib != lib) p = &(*p)->chain;
    return p;
}
static inline void vkpl_unlink(vkpl_state *s, vkpl_part *q) {
    if (q->older) q->older->newer = q->newer; else s->oldest = q->newer;
    if (q->newer) q->newer->older = q->older; else s->newest = q->older;
}
// A new program names lib. fresh: loaded for it just now; else it counts only if it is in here already (one compiled in play is not: it stays)
static inline void vkpl_note(vkpl_state *s, void *lib, int fresh, int kind, const void *key, size_t klen, uint64_t h, uint32_t raw, uint64_t now_ns) {
    vkpl_part **p = vkpl_slot(s, lib), *q = *p;
    if (q) vkpl_unlink(s, q);
    else {
        if (!fresh || !(q = (vkpl_part *)calloc(1, sizeof *q))) return;
        if (!(q->key = malloc(klen))) { free(q); return; }
        memcpy(q->key, key, klen); q->lib = lib; q->h = h; q->kind = kind; q->raw = raw; *p = q; s->n++;
    }
    q->t = now_ns; q->newer = NULL; q->older = s->newest;
    if (s->newest) s->newest->newer = q; else s->oldest = q;
    s->newest = q;
}
static inline int vkpl_due(const vkpl_state *s, uint64_t now_ns, uint32_t keep, uint64_t age_ns) { return s->n > keep && now_ns >= s->oldest->t && now_ns - s->oldest->t >= age_ns; }
// The oldest part past the newest keep ones and at least age_ns old, out of the state: the caller's (vkpl_free). NULL: none
static inline vkpl_part *vkpl_take(vkpl_state *s, uint64_t now_ns, uint32_t keep, uint64_t age_ns) {
    if (!vkpl_due(s, now_ns, keep, age_ns)) return NULL;
    vkpl_part *q = s->oldest; vkpl_unlink(s, q); *vkpl_slot(s, q->lib) = q->chain; q->chain = NULL; s->n--;
    return q;
}
static inline void vkpl_free(vkpl_part *q) { free(q->key); free(q); }
