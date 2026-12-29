// The replay's texture prepare (vka_tex.c vka_tex_prepare) as the [longframe] line reports it: its time by part, readable by the game's thread while it still runs. A present that
// waited for the texture lock can return while the prepare goes on (it lets the lock go while it makes an image), so time added only at its end would be in the next frame's line.
// One writer at a time (the thread that records); any reader. Header only: dm/host/tests/t_longframe.c tests it
#ifndef VKA_LFWAIT_H
#define VKA_LFWAIT_H
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { LFW_START, LFW_WRITES, LFW_GPUW, LFW_CHANGED, LFW_TABLES, LFW_DEAD, LFW_LIMIT, LFW_N };   // the prepare's parts, in the order they run; the last two inside another (lfw_sub)
static const char *const lfw_name[LFW_N] = {"pool reads and pruning", "queued writes", "storage the GPU wrote", "changed textures", "tables and first uses", "the search for dead images", "the memory check"};
typedef struct { _Atomic uint32_t seq; _Atomic int part; _Atomic uint64_t t0, n, ns[LFW_N]; } vka_lfw;   // part: the running one + 1, 0 = none
typedef struct { uint64_t n, ns[LFW_N]; } vka_lfw_sum;

static inline void lfw_part(vka_lfw *w, int part, uint64_t now) {   // part begins (the one before it ends); -1: the prepare is over
    uint32_t s = atomic_load_explicit(&w->seq, memory_order_relaxed);
    int p = atomic_load_explicit(&w->part, memory_order_relaxed) - 1; uint64_t t0 = atomic_load_explicit(&w->t0, memory_order_relaxed);
    atomic_store_explicit(&w->seq, s + 1, memory_order_relaxed); atomic_thread_fence(memory_order_release);
    if (p >= 0 && now > t0) atomic_store_explicit(&w->ns[p], atomic_load_explicit(&w->ns[p], memory_order_relaxed) + (now - t0), memory_order_relaxed);
    atomic_store_explicit(&w->part, part + 1, memory_order_relaxed); atomic_store_explicit(&w->t0, now, memory_order_relaxed);
    atomic_store_explicit(&w->seq, s + 2, memory_order_release);
}
// 3DECKER-NX: a part inside another, only while a prepare runs: returns the part it stops, for lfw_back. Two jobs run once every 60 frames under the texture lock, and "pool reads and
// pruning" held both: in #3030 (FC 27, Adreno 735) all 6 long frames that name it are at the same frame number modulo 60, 3.6-4.9 ms each, and 10 of 10 in another report
static inline int lfw_sub(vka_lfw *w, int part, uint64_t now) {
    int was = atomic_load_explicit(&w->part, memory_order_relaxed) - 1;
    if (was >= 0) lfw_part(w, part, now);
    return was;
}
static inline void lfw_back(vka_lfw *w, int was, uint64_t now) { if (was >= 0) lfw_part(w, was, now); }
static inline void lfw_count(vka_lfw *w) { atomic_fetch_add_explicit(&w->n, 1, memory_order_relaxed); }   // a texture read again from its storage
static inline void lfw_read(vka_lfw *w, uint64_t now, vka_lfw_sum *o) {   // the totals up to now, the running part's time so far included
    int p = -1, ok = 0; uint64_t t0 = 0;
    for (int k = 0; k < 10000 && !ok; k++) {   // (the writer holds it for a few stores; a writer the system took off its core meanwhile is not waited for)
        uint32_t s = atomic_load_explicit(&w->seq, memory_order_acquire);
        for (int i = 0; i < LFW_N; i++) o->ns[i] = atomic_load_explicit(&w->ns[i], memory_order_relaxed);
        p = atomic_load_explicit(&w->part, memory_order_relaxed) - 1; t0 = atomic_load_explicit(&w->t0, memory_order_relaxed);
        atomic_thread_fence(memory_order_acquire);
        ok = !(s & 1) && atomic_load_explicit(&w->seq, memory_order_relaxed) == s;
    }
    if (ok && p >= 0 && now > t0) o->ns[p] += now - t0;   // 3DECKER-NX: not from between a writer's stores: the part that ended may be in ns already and still look like the running one (the next reading has the rest)
    o->n = atomic_load_explicit(&w->n, memory_order_relaxed);
}
static inline double lfw_ms(uint64_t now, uint64_t was) { return now > was ? (now - was) / 1e6 : 0; }

// The line's first remark, right after "submit+present <ms>": what the game's thread waited for, the prepare with its longest part, the new images. What took no time is left out
typedef struct { uint64_t room, lock, reg, pq, nimg, img_ns; vka_lfw_sum prep; } vka_lfw_tot;   // cumulative; room: the job queue, lock: the present's wait for the texture lock, reg: the registrations', pq: the present queue
static inline void lfw_add(char *b, size_t n, const char *s) {
    size_t o = strlen(b);
    if (o < n) snprintf(b + o, n - o, "%s", s);
}
static inline void lfw_head(char *b, size_t n, const vka_lfw_tot *a, const vka_lfw_tot *was) {
    if (!n) return;
    b[0] = 0;
    char out[280] = "", s[120];
    const struct { const char *what; double ms; } w[] = {{"replay worker", lfw_ms(a->room, was->room)}, {"texture lock", lfw_ms(a->lock, was->lock)},
                                                         {"texture lock to register", lfw_ms(a->reg, was->reg)}, {"present queue", lfw_ms(a->pq, was->pq)}};
    for (size_t i = 0; i < sizeof w / sizeof *w; i++) if (w[i].ms >= 0.05) { snprintf(s, sizeof s, "%s the %s %.1f", out[0] ? "," : "game waited for", w[i].what, w[i].ms); lfw_add(out, sizeof out, s); }
    double all = 0, top = 0; int k = 0;
    for (int i = 0; i < LFW_N; i++) { double m = lfw_ms(a->prep.ns[i], was->prep.ns[i]); all += m; if (m > top) top = m, k = i; }
    if (all >= 0.05) { snprintf(s, sizeof s, "%stexture prepare %.1f ms, %s %.1f, %llu read again", out[0] ? "; " : "", all, lfw_name[k], top, (unsigned long long)(a->prep.n - was->prep.n)); lfw_add(out, sizeof out, s); }
    if (a->nimg != was->nimg) { snprintf(s, sizeof s, "%snew images %llu, %.1f ms", out[0] ? "; " : "", (unsigned long long)(a->nimg - was->nimg), lfw_ms(a->img_ns, was->img_ns)); lfw_add(out, sizeof out, s); }
    if (out[0]) snprintf(b, n, " (%s)", out);
}
#endif
