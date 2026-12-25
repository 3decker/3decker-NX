// 3DECKER-NX: what each prewarm record cost to compile on this driver and how many runs used it (DM_VK_PREWARM_COST, vka_pso.c pwc_*), and the order that puts the
// costliest first, as our Switch 2 engine does (s2/dm/gfx/vk_android/vka_pwpriority.h). A file of its own beside the prewarm list, whose format it leaves alone:
// a header and one entry a record. Free of Vulkan for the unit test (dm/host/tests/t_android_pwcost.c)
#ifndef VKA_PWCOST_H
#define VKA_PWCOST_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { PWC_MAX = 32768 };   // entries kept
#define PWC_MAGIC "DMPWCST1"
typedef struct { char magic[8]; uint64_t layout; uint32_t n, ent_size; } pwc_hdr;
typedef struct { uint64_t h; uint32_t peak_ms, sessions; } pwc_ent;   // h: vka_pw_hash; peak_ms: the longest compile seen (later ones are cache hits); sessions: runs that used it
typedef struct { pwc_ent e; uint32_t used; } pwc_slot;               // used: counted in this run
typedef struct { pwc_slot *s; size_t cap, n; } pwc_tab;              // open addressing, a power of two; h 0 = free

static inline pwc_slot *pwc_find(const pwc_tab *t, uint64_t h) {
    if (!t->cap || !h) return NULL;
    size_t j = h & (t->cap - 1);
    for (; t->s[j].e.h; j = (j + 1) & (t->cap - 1)) if (t->s[j].e.h == h) return &t->s[j];
    return NULL;
}
static inline pwc_slot *pwc_get(pwc_tab *t, uint64_t h) {   // found or added; NULL: full, no memory, or no hash
    pwc_slot *f = pwc_find(t, h);
    if (f || !h || t->n >= PWC_MAX) return f;
    if (2 * (t->n + 1) > t->cap) {
        size_t nc = t->cap ? 2 * t->cap : 1024; pwc_slot *ns = calloc(nc, sizeof *ns); if (!ns) return NULL;
        for (size_t i = 0; i < t->cap; i++) if (t->s[i].e.h) { size_t j = t->s[i].e.h & (nc - 1); while (ns[j].e.h) j = (j + 1) & (nc - 1); ns[j] = t->s[i]; }
        free(t->s); t->s = ns; t->cap = nc;
    }
    size_t j = h & (t->cap - 1); while (t->s[j].e.h) j = (j + 1) & (t->cap - 1);
    t->s[j].e.h = h; t->n++; return &t->s[j];
}
// One compile (ns; 0: only used) of a record; used: the game asked for it. 1 = the file has something new
static inline int pwc_note(pwc_tab *t, uint64_t h, uint64_t ns, int used) {
    pwc_slot *s = pwc_get(t, h); if (!s) return 0;
    uint64_t ms = ns / 1000000u; int ch = 0;
    if (ms > UINT32_MAX) ms = UINT32_MAX;
    if (ms > s->e.peak_ms) { s->e.peak_ms = (uint32_t)ms; ch = 1; }
    if (used && !s->used) { s->used = 1; if (s->e.sessions < UINT32_MAX) s->e.sessions++; ch = 1; }
    return ch;
}
// A file's entries into an empty table; NULL, or why it is not used
static inline const char *pwc_parse(const void *d, size_t len, uint64_t layout, pwc_tab *t) {
    pwc_hdr h; if (len < sizeof h) return "too short";
    memcpy(&h, d, sizeof h);
    if (memcmp(h.magic, PWC_MAGIC, 8) || h.ent_size != sizeof(pwc_ent)) return "another format";
    if (h.layout != layout) return "another key layout";
    if (h.n > PWC_MAX || len != sizeof h + (size_t)h.n * sizeof(pwc_ent)) return "damaged";
    for (uint32_t i = 0; i < h.n; i++) {
        pwc_ent e; memcpy(&e, (const char *)d + sizeof h + i * sizeof e, sizeof e);
        pwc_slot *s = pwc_get(t, e.h); if (s) s->e = e;
    }
    return NULL;
}
// The file's bytes: the entries keep() allows (records still in the list). NULL: no memory
static inline void *pwc_format(const pwc_tab *t, uint64_t layout, int (*keep)(uint64_t), size_t *len) {
    uint8_t *d = malloc(sizeof(pwc_hdr) + (t->n ? t->n : 1) * sizeof(pwc_ent)); if (!d) return NULL;
    pwc_hdr h; memset(&h, 0, sizeof h); memcpy(h.magic, PWC_MAGIC, 8); h.layout = layout; h.ent_size = sizeof(pwc_ent);
    for (size_t i = 0; i < t->cap; i++) if (t->s[i].e.h && (!keep || keep(t->s[i].e.h))) memcpy(d + sizeof h + h.n++ * sizeof(pwc_ent), &t->s[i].e, sizeof(pwc_ent));
    memcpy(d, &h, sizeof h); *len = sizeof h + h.n * sizeof(pwc_ent);
    return d;
}

// Its place: the longest compile, weighed by the number of runs that used it (one more for each doubling); 0: never used or not known
static inline uint64_t pwc_score(const pwc_ent *e) {
    uint32_t w = 0; for (uint32_t s = e ? e->sessions : 0; s; s >>= 1) w++;
    return e ? ((uint64_t)e->peak_ms + 1) * w : 0;
}
typedef struct { uint64_t score; uint32_t i; } pwc_pick;
static inline int pwc_cmp(const void *a, const void *b) {
    const pwc_pick *x = a, *y = b;
    return x->score != y->score ? (x->score > y->score ? -1 : 1) : (x->i > y->i) - (x->i < y->i);
}
// n records of one kind, order[] filled with their indices: the highest scores first, every fourth from the list's own order, so new or never measured records still get
// their turn. A permutation always; 0: no memory (order[] is the list's own)
static inline int pwc_order(const uint64_t *score, uint32_t n, uint32_t *order) {
    for (uint32_t i = 0; i < n; i++) order[i] = i;
    pwc_pick *p = malloc((n ? n : 1) * sizeof *p); uint8_t *taken = calloc(n ? n : 1, 1);
    if (!p || !taken) { free(p); free(taken); return 0; }
    for (uint32_t i = 0; i < n; i++) p[i] = (pwc_pick){score[i], i};
    qsort(p, n, sizeof *p, pwc_cmp);
    for (uint32_t k = 0, best = 0, own = 0; k < n; k++) {
        uint32_t c;
        if (k % 4 == 3) { while (taken[own]) own++; c = own; } else { while (taken[p[best].i]) best++; c = p[best].i; }
        taken[c] = 1; order[k] = c;
    }
    free(p); free(taken); return 1;
}
#endif
