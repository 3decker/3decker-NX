// 3DECKER-NX: pipelines the driver's compiler crashed on (DM_VK_PSO_CRASH_MEMO, off by default), free of Vulkan so dm/host/tests/t_android_psocrash.c can check it.
// A driver that faults inside vkCreateGraphicsPipelines ends the game, and the next start makes the same pipeline and ends at the same place (report 551: Bayonetta on a
// Mali-G615, a null read in the driver's shader compiler on vk-psoasync). The host cannot go on after such a fault, but it can remember it:
//  - the crash report's hook (vka_pso.c build_explain, on the faulting thread) appends the pipeline's hash to <pipeline cache>.crashed. Only a real fault on a thread that is
//    inside the driver's compile writes there: a game closed, killed for memory or stopped by its own error leaves nothing;
//  - at the next start a pipeline found there once is made with VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT (the same picture, if the fault is in the optimizer), and one
//    found twice or more is not made: its draws are skipped, as those of a pipeline the driver refuses.
//    On Arm's own driver (the Mali engine) one crash is enough (retry 0): each pipeline the reports show made without optimization ended the game again in the same place
//    (3220, 3240: Luigi's Mansion 2 on r44p1), the same pairs crash it on other phones and driver releases (2108 and 2944, 551 and 2774, 1017 and 2210), and it compiles one
//    pipeline at a time there, so neither the optimizer nor the number of threads is what it trips on.
//  - a vertex shader that crashed it with two different pixel shaders is left out with every pixel shader: each start got past the last pair and ended on the next one (NBA 2K26 on a
//    Mali-G715). After Cherry Native bf23d784 (GPL-3.0). Only crashes of a run in which that shader had not been made with any other pixel shader count: a plain full-screen vertex
//    shader before two bad pixel shaders is not at fault, and leaving it out would take the whole picture.
// The file is words: a crash is its pipeline's hash, and after it, when its vertex shader is suspected, VKPX_SHADERS, the vertex and the pixel shader's keys (a file from before has the
// hashes alone and reads as it did). It starts with a tag of the app's build and the driver: another of either starts it empty, so a fixed shader or driver gets its try
#ifndef VKA_PSOCRASH_H
#define VKA_PSOCRASH_H
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

#define VKPX_MAGIC 0x3148535243504e50ull   // "PNPCRSH1"
#define VKPX_SHADERS 0x3153564853504e50ull // "PNPSHVS1": the next two words are the shaders of the crash before it
enum { VKPX_MAX = 256, VKPX_HEAD = 2, VKPX_REC = 4, VKPX_OK = 8192 };   // crashes read at most; the header's words: magic, tag; a crash's words at most; vkpx_ok_put's table
typedef struct { uint64_t h, vs, fs; } vkpx_rec;   // vs: 0 = not suspected
enum vkpx_act { VKPX_NORMAL, VKPX_PLAIN, VKPX_SKIP };

#define VKPX_SEED 0xcbf29ce484222325ull
static inline uint64_t vkpx_hash(uint64_t h, const void *p, size_t n) {   // FNV-1a
    const uint8_t *b = (const uint8_t *)p;
    for (size_t i = 0; i < n; i++) h = (h ^ b[i]) * 0x100000001b3ull;
    return h;
}
// w: the file's n whole words. The crashes in it (list, room for VKPX_MAX), or -1: no file of this build and driver, start it again
static inline int vkpx_load(const uint64_t *w, size_t n, uint64_t tag, vkpx_rec *list) {
    if (n < VKPX_HEAD || w[0] != VKPX_MAGIC || w[1] != tag) return -1;
    int k = 0;
    for (size_t i = VKPX_HEAD; i < n; i++) {
        if (w[i] == VKPX_SHADERS) { if (k && i + 2 < n) { list[k - 1].vs = w[i + 1]; list[k - 1].fs = w[i + 2]; } i += 2; continue; }
        if (k == VKPX_MAX) break;
        list[k++] = (vkpx_rec){w[i], 0, 0};
    }
    return k;
}
// retry: a pipeline found once gets its try without optimization
static inline enum vkpx_act vkpx_action(const vkpx_rec *list, int n, uint64_t h, int retry) {
    int c = 0; for (int i = 0; i < n; i++) c += list[i].h == h;
    return c == 0 ? VKPX_NORMAL : c == 1 && retry ? VKPX_PLAIN : VKPX_SKIP;
}
// 1 = the vertex shader has two pipelines that are left out, with different pixel shaders: it is left out with every other
static inline int vkpx_vertex(const vkpx_rec *list, int n, uint64_t vs, int retry) {
    int first = -1;
    for (int i = 0; vs && i < n; i++) {
        if (list[i].vs != vs || vkpx_action(list, n, list[i].h, retry) != VKPX_SKIP) continue;
        if (first < 0) first = i; else if (list[i].fs != list[first].fs) return 1;
    }
    return 0;
}
// The vertex shaders this run has made a pipeline of (t: VKPX_OK words, zero at the start). Any thread; read by the crash report, so no lock. One that finds no room is not kept
static inline void vkpx_ok_put(_Atomic uint64_t *t, uint64_t vs) {
    for (unsigned i = 0; vs && i < 32; i++) {
        uint64_t was = 0; _Atomic uint64_t *e = &t[(vs + i) % VKPX_OK];
        if (atomic_load_explicit(e, memory_order_relaxed) == vs || atomic_compare_exchange_strong(e, &was, vs) || was == vs) return;
    }
}
static inline int vkpx_ok_has(_Atomic uint64_t *t, uint64_t vs) {
    for (unsigned i = 0; vs && i < 32; i++) if (atomic_load_explicit(&t[(vs + i) % VKPX_OK], memory_order_relaxed) == vs) return 1;
    return 0;
}
// A crash's words for the file (w: VKPX_REC of them), and how many
static inline size_t vkpx_words(uint64_t *w, uint64_t h, uint64_t vs, uint64_t fs, _Atomic uint64_t *ok) {
    w[0] = h; if (!vs || vkpx_ok_has(ok, vs)) return 1;
    w[1] = VKPX_SHADERS; w[2] = vs; w[3] = fs; return VKPX_REC;
}
#endif
