// 3DECKER-NX: what the GPU was doing, in the report of a crash or an abort (crash.c crash_gpu_state): the timeline, the first submissions not done and the last one, and what was being recorded. Reports
// #3492 and #4346 (Tears of the Kingdom, Adreno 740) end in an abort of Android's own drawing after the GPU was reset, before this engine's fence wait could tell of the hang: nothing said what the GPU
// had. The same file in dm/gfx/vk_android, dm/gfx/vk_android_mali and s2/dm/gfx/vk_android. Free of Vulkan (dm/tools/tests/test_crash_gpu_state.py).
// Called in the signal handler, while any thread may hold any lock: only what the caller read from memory, no allocation, no stdio, no lock, no driver call. Each line is one write(). The numbers are
// read while other threads may go on changing them, so a line may mix two moments; a submission is printed only when its record carries the number asked for
#ifndef VKA_CRASHGPU_H
#define VKA_CRASHGPU_H
#include <stddef.h>
#include <stdint.h>

enum { VKCG_LINE = 320, VKCG_SHOWN = 3 };   // a line's bytes, its newline too; the most submissions not done that are printed, the last one apart
typedef struct { uint64_t fence, frame, queue, draws, ops, skipped, t_ns, sub_ns; } vkcg_sub;   // vka_exec.c g_hrec: sub_ns 0: its commit had not returned from the submit
typedef struct { uint64_t draws, dispatches, copies, vs, fs, cs, ind; } vkcg_part;
typedef struct {
    uint64_t done, queued, reserved, now, frame; int hung;
    const vkcg_sub *sub; unsigned nsub;                     // the ring, by fence % nsub
    int pass; uint32_t w, h, part; vkcg_part rec;           // being recorded: whether a render pass is open and its area; the submission's part, from 1 (0: none being recorded)
    uint32_t sparts; vkcg_part stuck;                       // the first submission not done: its parts (0: not known any more) and what the last of them held
} vkcg_state;

typedef struct { char b[VKCG_LINE]; size_t n; } vkcg_line;
static inline void vkcg_c(vkcg_line *l, char c) { if (l->n < VKCG_LINE - 1) l->b[l->n++] = c; }   // (one byte left for the newline)
static inline void vkcg_t(vkcg_line *l, const char *s) { while (*s) vkcg_c(l, *s++); }
static inline void vkcg_u(vkcg_line *l, const char *before, uint64_t v) { char d[20]; int n = 0; vkcg_t(l, before); do d[n++] = (char)('0' + v % 10); while (v /= 10); while (n) vkcg_c(l, d[--n]); }
static inline void vkcg_x(vkcg_line *l, const char *before, uint64_t v) { vkcg_t(l, before); for (int i = 15; i >= 0; i--) vkcg_c(l, "0123456789abcdef"[v >> (4 * i) & 15]); }
static inline void vkcg_ms(vkcg_line *l, const char *before, uint64_t ns) { vkcg_u(l, before, ns / 1000000); vkcg_t(l, " ms"); }
static inline void vkcg_start(vkcg_line *l) { l->n = 0; vkcg_t(l, "[dm] GPU at crash: "); }
static inline void vkcg_end(vkcg_line *l, void (*out)(const char *, size_t)) { l->b[l->n++] = '\n'; out(l->b, l->n); }
static inline void vkcg_held(vkcg_line *l, const vkcg_part *p) {
    vkcg_u(l, "", p->draws); vkcg_u(l, " draws, ", p->dispatches); vkcg_u(l, " dispatches, ", p->copies); vkcg_t(l, " clears / copies");
    if (p->draws) { vkcg_x(l, "; last draw vs ", p->vs); vkcg_x(l, " fs ", p->fs); }
    if (p->dispatches) vkcg_x(l, "; last dispatch cs ", p->cs);
    if (p->ind) vkcg_x(l, "; last indirect arguments at ", p->ind);
}
static inline int vkcg_say_sub(vkcg_line *l, const vkcg_state *s, uint64_t f, const char *what, void (*out)(const char *, size_t)) {
    vkcg_sub r = s->sub[f % s->nsub];
    if (!f || r.fence != f) return 0;
    vkcg_start(l); vkcg_t(l, what); vkcg_u(l, " submission ", f); vkcg_u(l, " (frame ", r.frame); vkcg_u(l, ", queue serial ", r.queue); vkcg_u(l, "): ", r.draws); vkcg_u(l, " draws, ", r.ops);
    vkcg_u(l, " clears / copies, ", r.skipped); vkcg_ms(l, " skipped, recorded in ", r.t_ns);
    if (r.sub_ns) { vkcg_ms(l, ", handed to the queue ", s->now > r.sub_ns ? s->now - r.sub_ns : 0); vkcg_t(l, " before"); } else vkcg_t(l, ", its submit had not returned");
    vkcg_end(l, out); return 1;
}
// At most VKCG_SHOWN + 4 lines
static inline void vkcg_say(const vkcg_state *s, void (*out)(const char *, size_t)) {
    vkcg_line l; uint64_t last = s->queued > s->done ? s->queued : s->done, f = s->done + 1;
    vkcg_start(&l); vkcg_u(&l, "timeline done ", s->done); vkcg_u(&l, ", queued ", s->queued); vkcg_u(&l, ", reserved ", s->reserved); vkcg_u(&l, "; ", last - s->done);
    vkcg_t(&l, " handed over and not done; "); vkcg_t(&l, s->hung ? "a GPU hang was declared before (its lines are above)" : "no GPU hang declared"); vkcg_end(&l, out);
    for (int n = 0; f <= last && n < VKCG_SHOWN; f++, n++) {
        vkcg_say_sub(&l, s, f, n ? "waiting" : "first not done,", out);
        if (!n && s->sparts) { vkcg_start(&l); vkcg_u(&l, "its last part of ", s->sparts); vkcg_t(&l, ": "); vkcg_held(&l, &s->stuck); vkcg_end(&l, out); }
    }
    if (last >= f || last == s->done) vkcg_say_sub(&l, s, last, "last", out);
    vkcg_start(&l);
    if (!s->part) vkcg_t(&l, "no submission being recorded");
    else {
        vkcg_u(&l, "being recorded: frame ", s->frame); vkcg_u(&l, " part ", s->part);
        if (s->pass) { vkcg_u(&l, ", in a render pass of ", s->w); vkcg_u(&l, " x ", s->h); } else vkcg_t(&l, ", in no render pass");
        vkcg_t(&l, "; "); vkcg_held(&l, &s->rec);
    }
    vkcg_end(&l, out);
}
#endif
