// 3DECKER-NX: what the crash report says about the pipelines being made when the process aborts (SIGABRT), free of Vulkan so a test (dm/host/tests/t_android_abortnote.c) checks it.
// A driver's compiler that cannot allocate ends in std::bad_alloc and abort(), and report #3457 (Ocarina of Time, 66,083 memory maps of 65,530) did not say which shaders were
// being compiled: build_explain (vka_pso.c) runs for a fault only.
// Called in the signal handler, with the aborting thread possibly inside the allocator: only the caller's stack and what it already read, no stdio, no floating point (bionic's
// %f takes memory from the heap), no lock, no /proc. Each line is one write()
#ifndef VKA_ABORTNOTE_H
#define VKA_ABORTNOTE_H
#include <stddef.h>
#include <stdint.h>

enum { VKAN_LINE = 256, VKAN_WHAT = 48 };   // a line's bytes, its newline too; the most of a build's kind that is printed
typedef struct { char b[VKAN_LINE]; size_t n; } vkan_line;
typedef struct { const char *what; uint64_t vs, fs, t0; uint32_t tid; } vkan_build;   // tid 0: a free slot
typedef struct { long n, max; uint64_t at; } vkan_count;                              // a count of the memory maps (n < 0: none yet) and when it was read (0: not known)

static inline void vkan_c(vkan_line *l, char c) { if (l->n < VKAN_LINE - 1) l->b[l->n++] = c; }   // (one byte left for the newline)
static inline void vkan_s(vkan_line *l, const char *s, size_t most) { for (size_t i = 0; s && i < most && s[i]; i++) vkan_c(l, s[i]); }
static inline void vkan_t(vkan_line *l, const char *s) { vkan_s(l, s, VKAN_LINE); }
static inline void vkan_u(vkan_line *l, uint64_t v) { char d[20]; int n = 0; do d[n++] = (char)('0' + v % 10); while (v /= 10); while (n) vkan_c(l, d[--n]); }
static inline void vkan_x(vkan_line *l, uint64_t v, int width) { for (int i = 15; i >= 0; i--) if (i < width || v >> (4 * i)) vkan_c(l, "0123456789abcdef"[v >> (4 * i) & 15]); }
static inline void vkan_secs(vkan_line *l, uint64_t ns) { uint64_t t = ns / 100000000ull; vkan_u(l, t / 10); vkan_c(l, '.'); vkan_c(l, (char)('0' + t % 10)); vkan_t(l, " s"); }
static inline void vkan_maps(vkan_line *l, const vkan_count *c, uint64_t now) {
    if (c->n < 0) { vkan_t(l, "not counted yet"); return; }
    vkan_u(l, (uint64_t)c->n); vkan_t(l, " of "); vkan_u(l, c->max > 0 ? (uint64_t)c->max : 0);
    if (c->at) { vkan_c(l, ' '); vkan_secs(l, now > c->at ? now - c->at : 0); vkan_t(l, " before"); }
}
// The lines: the last counts (the maps thread's, the compile gate's), then one for each build. out takes a whole line with its newline. At most n + 1 lines
static inline void vkan_note(const vkan_build *b, int n, const vkan_count *maps, const vkan_count *gate, uint32_t me, uint64_t now, void (*out)(const char *, size_t)) {
    vkan_line l = {.n = 0}; int k = 0;
    for (int i = 0; i < n; i++) k += b[i].tid != 0;
    vkan_t(&l, "[dm] abort vk: memory maps, last counts: "); vkan_maps(&l, maps, now); vkan_t(&l, " (maps thread), "); vkan_maps(&l, gate, now);
    vkan_t(&l, " (compile gate); pipelines being made: "); vkan_u(&l, (uint64_t)k);
    l.b[l.n++] = '\n'; out(l.b, l.n);
    for (int i = 0; i < n; i++) {
        if (!b[i].tid) continue;
        l.n = 0;
        vkan_t(&l, "[dm] abort vk: being made for "); vkan_secs(&l, now > b[i].t0 ? now - b[i].t0 : 0); vkan_t(&l, ": "); vkan_s(&l, b[i].what ? b[i].what : "?", VKAN_WHAT);
        vkan_t(&l, ", shaders "); vkan_x(&l, b[i].vs, 16); vkan_t(&l, " / "); vkan_x(&l, b[i].fs, 16); vkan_t(&l, ", thread 0x"); vkan_x(&l, b[i].tid, 1);
        if (b[i].tid == me) vkan_t(&l, " (the one that aborted)");
        l.b[l.n++] = '\n'; out(l.b, l.n);
    }
}
#endif
