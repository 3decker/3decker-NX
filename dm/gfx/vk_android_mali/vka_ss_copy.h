// 3DECKER-NX: save states in the copy mode (DM_VK_MALI_STAGING), free of Vulkan so that a test can run it (dm/tools/tests/test_mali_save_states.py). There the GPU works on a
// copy of the game's memory. A save state carries the game's memory, so:
// - before one is made (and before one is loaded) everything the GPU wrote is brought back into the game's memory. If any of it cannot be, nothing is saved: a state that
//   lacks bytes the GPU wrote would load into a broken game;
// - after one is loaded all of the game's memory is sent to the GPU's copy again.
// The game's threads stand, the GPU is idle and the replay is empty while either runs (hle_savestate.c hold)
#ifndef VKA_SS_COPY_H
#define VKA_SS_COPY_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { uint64_t lo, hi; } vkss_run;
typedef struct { vkss_run *v; size_t n, cap; int lost; } vkss_list;   // lost: a range did not fit (no memory)
static inline void vkss_add(vkss_list *l, uint64_t lo, uint64_t hi) {
    if (hi <= lo) return;
    if (l->n == l->cap) {
        size_t c = l->cap ? 2 * l->cap : 256; vkss_run *v = realloc(l->v, c * sizeof *v);
        if (!v) { l->lost = 1; return; }
        l->v = v; l->cap = c;
    }
    l->v[l->n++] = (vkss_run){lo, hi};
}
static inline int vkss_cmp(const void *a, const void *b) { const vkss_run *x = a, *y = b; return x->lo != y->lo ? (x->lo < y->lo ? -1 : 1) : x->hi != y->hi ? (x->hi < y->hi ? -1 : 1) : 0; }
static inline void vkss_merge(vkss_list *l) {   // sorted, no two that overlap or touch
    size_t k = 0; if (l->n > 1) qsort(l->v, l->n, sizeof *l->v, vkss_cmp);
    for (size_t i = 0; i < l->n; i++) if (k && l->v[i].lo <= l->v[k - 1].hi) { if (l->v[i].hi > l->v[k - 1].hi) l->v[k - 1].hi = l->v[i].hi; } else l->v[k++] = l->v[i];
    l->n = k;
}
enum { VKSS_NONE, VKSS_COPY, VKSS_SHARED };   // memory the GPU has not got (a gap, a range given back); has a copy of; works on itself
typedef struct {
    const char *(*lost)(void);                                              // GPU writes nobody followed: what they were, or NULL
    int (*wrote)(vkss_list *l);                                             // every range the GPU wrote that the game's memory may not have; 0: some of its work is not done
    int (*find)(uint64_t a, uint64_t n, uint64_t *run, uint64_t *phys);     // VKSS_*: what a is; *run: for how many of the n bytes that goes on; *phys: where in the game's memory a lies
    int (*move)(uint64_t phys, uint64_t n, int to_gpu);                     // between the two; 0: not possible
    void (*brought)(void);                                                  // the game's memory has everything: nothing of it is brought back again
    void (*segs)(vkss_list *l);                                             // all the memory the GPU has a copy of
    void (*sent)(void);                                                     // the GPU's copy is the game's memory again
} vkss_ops;
static inline int vkss_walk(const vkss_ops *o, const vkss_list *l, int to_gpu, uint64_t *bytes) {   // 0: a piece could not be moved
    for (size_t i = 0; i < l->n; i++) for (uint64_t a = l->v[i].lo; a < l->v[i].hi; ) {
        uint64_t left = l->v[i].hi - a, run = 0, phys = a; int k = o->find(a, left, &run, &phys);
        if (!run || run > left) run = left;
        if (k == VKSS_COPY) { if (!o->move(phys, run, to_gpu)) return 0; *bytes += run; }
        a += run;
    }
    return 1;
}
// The GPU's writes into the game's memory. strict: for a state about to be made; else only so that the two agree. 0: not, msg says why, and what is still to be brought back stays
// noted as it was (the bytes moved so far are the GPU's own newest, which the game's memory was to get anyway)
static inline int vkss_bring(const vkss_ops *o, int strict, uint64_t *bytes, char *msg, size_t n) {
    vkss_list l = {0}; int ok = 0; *bytes = 0;
    int all = o->wrote(&l);   // (first: it also takes in the GPU's own write logs, which can tell of writes that were lost)
    const char *w = strict ? o->lost() : NULL;
    if (w) snprintf(msg, n, "the graphics chip wrote memory the app could not follow, and that cannot be saved yet");
    else if (!all) snprintf(msg, n, "the GPU did not finish");
    else if (l.lost) snprintf(msg, n, "there is not enough memory");
    else { vkss_merge(&l); if (!(ok = vkss_walk(o, &l, 0, bytes))) snprintf(msg, n, "the graphics chip's memory could not be read"); }
    if (ok) o->brought();
    free(l.v); return ok;
}
static inline int vkss_send(const vkss_ops *o, uint64_t *bytes) {   // 0: the GPU's copy is not whole
    vkss_list l = {0}; *bytes = 0; o->segs(&l); vkss_merge(&l);
    int ok = !l.lost && vkss_walk(o, &l, 1, bytes); if (ok) o->sent();
    free(l.v); return ok;
}
#endif
