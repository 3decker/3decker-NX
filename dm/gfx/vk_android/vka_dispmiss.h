// 3DECKER-NX: the dispatches the game recorded that this host did not run, by shader, call site and reason, for the line "dispatches not run up to frame N" beside the census of
// those that ran ("dispatches up to frame N", vka_draw.c). A dispatch left out is not an error the player sees in the log: World War Z records 23 a frame and 21 run, and
// nothing said which two or why. Every recorded dispatch is counted once and ends as run or as missed (vkdm_op), so recorded less run is what the line names; the draws a render
// condition leaves out are counted with it, as nothing else does. Cumulative: one writer (the thread that records), any reader, which keeps its last reading; no lock.
// The same file in the three engines (Adreno, Mali, Switch 2; dm/tools/tests/test_dispmiss.py). Header only: dm/host/tests/t_dispmiss.c tests it.
// Feedback.java's kind "dispatches" keeps the line on the phone
#ifndef VKA_DISPMISS_H
#define VKA_DISPMISS_H
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { VKDM_RAN, VKDM_OTHER, VKDM_NOCB, VKDM_OFF, VKDM_COND, VKDM_NOLIB, VKDM_MISSING, VKDM_REFUSED, VKDM_NOSHADER, VKDM_LAYOUT, VKDM_PENDING, VKDM_PIPE, VKDM_ARGS, VKDM_SPILL,
       VKDM_WALK, VKDM_BIND, VKDM_UPSCALER, VKDM_NDVE, VKDM_SWITCH, VKDM_N };
static const char *const vkdm_name[VKDM_N] = {
    "run", "reason not noted", "no command buffer open", "drawing off or the device lost", "render condition", "no shader library", "not in the shader library", "shader refused",
    "no compute shader bound", "no pipeline layout", "pipeline still being made", "pipeline not made", "arguments not in placed memory", "no shared memory buffer",
    "a binding has no meaning here", "bindings not set", "replaced by the host's upscaler", "left out on purpose (DM_VK_SKIP_NDVE)", "left out by a diagnostic switch"};

enum { VKDM_SLOTS = 256, VKDM_TOP = 6 };
typedef struct { uint64_t key, caller; int why; _Atomic uint64_t n; } vkdm_slot;   // n 0: free; the rest is written before n, once
typedef struct { _Atomic uint64_t rec, run, miss, full, cond_draws; vkdm_slot s[VKDM_SLOTS]; } vkdm;   // full: missed with no slot left (counted in miss)
typedef struct { uint64_t rec, miss, cond_draws, n[VKDM_SLOTS], frame; } vkdm_was;   // the reader's last reading

static inline void vkdm_inc(_Atomic uint64_t *n) { atomic_store_explicit(n, atomic_load_explicit(n, memory_order_relaxed) + 1, memory_order_release); }   // (one writer)

// One recorded dispatch's end: why is VKDM_RAN or what stopped it
static inline void vkdm_op(vkdm *m, int why, uint64_t key, uint64_t caller) {
    vkdm_inc(&m->rec);
    if (why == VKDM_RAN) { vkdm_inc(&m->run); return; }
    if (why < 0 || why >= VKDM_N) why = VKDM_OTHER;
    vkdm_inc(&m->miss);
    uint64_t h = (key ^ caller * 0x9e3779b97f4a7c15ull ^ (uint64_t)why << 32) * 0xff51afd7ed558ccdull;
    for (unsigned k = 0; k < VKDM_SLOTS; k++) {
        vkdm_slot *s = &m->s[((h >> 56) + k) % VKDM_SLOTS];
        if (!atomic_load_explicit(&s->n, memory_order_relaxed)) { s->key = key; s->caller = caller; s->why = why; }
        else if (s->key != key || s->caller != caller || s->why != why) continue;
        vkdm_inc(&s->n); return;
    }
    vkdm_inc(&m->full);
}

static inline size_t vkdm_put(char *b, size_t n, size_t o, uint64_t c, uint64_t frames) {   // "2.0 a frame", or "3 in all" for what a rate would show as 0.0
    if (o >= n) return o;
    int w = c && 20 * c < frames ? snprintf(b + o, n - o, "%llu in all", (unsigned long long)c) : snprintf(b + o, n - o, "%.1f a frame", (double)c / (double)frames);
    return o + (w > 0 ? (size_t)w : 0);
}

// The line of what came since the last call; 0 and an empty b when nothing was left out. where: a call site's module and offset (vka_mod_off)
static inline int vkdm_text(char *b, size_t n, const vkdm *m, vkdm_was *was, uint64_t frame, int (*where)(uint64_t, const char **, uint64_t *)) {
    vkdm_was a = {.frame = frame}; uint64_t d[VKDM_SLOTS], shown = 0; int top[VKDM_TOP], nt = 0;
    a.miss = atomic_load_explicit(&m->miss, memory_order_acquire); a.rec = atomic_load_explicit(&m->rec, memory_order_acquire);
    a.cond_draws = atomic_load_explicit(&m->cond_draws, memory_order_acquire);
    for (int i = 0; i < VKDM_SLOTS; i++) {
        a.n[i] = atomic_load_explicit(&m->s[i].n, memory_order_acquire); d[i] = a.n[i] - was->n[i];
        if (!d[i]) continue;
        int j; if (nt < VKDM_TOP) j = nt++; else if (d[i] > d[top[VKDM_TOP - 1]]) j = VKDM_TOP - 1; else continue;
        for (; j > 0 && d[top[j - 1]] < d[i]; j--) top[j] = top[j - 1];
        top[j] = i;
    }
    uint64_t nf = frame > was->frame ? frame - was->frame : 0, miss = a.miss - was->miss, rec = a.rec - was->rec, cd = a.cond_draws - was->cond_draws;
    *was = a; if (n) b[0] = 0;
    if (!n || !nf || (!miss && !cd)) return 0;
    int w = snprintf(b, n, "dispatches not run up to frame %llu: ", (unsigned long long)frame); size_t o = w > 0 ? (size_t)w : 0;
    o = vkdm_put(b, n, o, miss, nf);
    if (o < n) o += (size_t)snprintf(b + o, n - o, " of %.1f recorded", (double)rec / (double)nf);
    for (int k = 0; k < nt; k++) {
        const vkdm_slot *s = &m->s[top[k]]; uint64_t off = s->caller; const char *mn = "?"; if (where) where(s->caller, &mn, &off);
        shown += d[top[k]];
        if (o < n) o += (size_t)(s->key ? snprintf(b + o, n - o, "%s %016llx from %s+%#llx ", k ? "," : ";", (unsigned long long)s->key, mn, (unsigned long long)off)
                                        : snprintf(b + o, n - o, "%s a shader with no key from %s+%#llx ", k ? "," : ";", mn, (unsigned long long)off));
        o = vkdm_put(b, n, o, d[top[k]], nf);
        if (o < n) o += (size_t)snprintf(b + o, n - o, ": %s", vkdm_name[s->why]);
    }
    if (miss > shown) { if (o < n) o += (size_t)snprintf(b + o, n - o, "; others "); o = vkdm_put(b, n, o, miss - shown, nf); }
    if (cd) { if (o < n) o += (size_t)snprintf(b + o, n - o, "; draws left out by a render condition "); vkdm_put(b, n, o, cd, nf); }
    return 1;
}
#endif
