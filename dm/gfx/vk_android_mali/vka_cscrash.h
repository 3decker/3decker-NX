// 3DECKER-NX: compute shaders whose compile crashed the driver (DM_VK_CS_CRASH_SKIP, on by default), free of Vulkan so dm/host/tests/t_android_cscrash.c can check it.
// The idea is nx2android's (5d8b2d2d by Tung Pham, MIT): Super Mario Bros. Wonder ended a few seconds after its first frame in every run on an Adreno 750, because the
// driver crashed on one compute shader the warm-up makes whether the game uses it or not. There a shader that crashed once is left out until the driver changes. Here none is
// left out for good, since a crash can also come from memory that ran out:
//  - the crash report's hook (vka_pso.c build_explain, on the faulting thread) appends a record to <pipeline cache>.cscrashed. Only a memory fault (SIGSEGV, SIGBUS) of a
//    thread inside vkCreateComputePipelines writes there: a game closed, killed for memory or stopped by its own error leaves nothing, and nor does a driver that aborts;
//  - a shader that crashed is made without optimization at the next start (the same result, if the fault is in the optimizer);
//  - one that crashed that way too is left out, with its dispatches, for the next 10 starts, then tried again; each further crash doubles that, up to 80;
//  - a try that works forgets the crashes without optimization, and another build of the app, driver or shader library forgets everything.
// The file: magic and tag, then records of two words, the shader's hash and what happened. Without a crash there is no file
#ifndef VKA_CSCRASH_H
#define VKA_CSCRASH_H
#include <stddef.h>
#include <stdint.h>

#define VKCC_MAGIC 0x3148535243534350ull   // "PCSCRSH1"
enum { VKCC_HEAD = 2, VKCC_MAX = 512, VKCC_STARTS = 10 };   // the header's words; records read at most (more: started again, everything forgotten); starts left out at first
enum vkcc_kind { VKCC_CRASH = 1, VKCC_CRASH_PLAIN = 2, VKCC_START = 3, VKCC_WORKED = 4 };   // START: a start that left something out (hash 0)
enum vkcc_act { VKCC_NORMAL, VKCC_PLAIN, VKCC_SKIP };
typedef struct { uint64_t h, kind; } vkcc_rec;

// w: the file's n whole words. Its records (list, room for VKCC_MAX), or -1: another build, driver or library, a file of another kind or a full one: start it again
static inline int vkcc_load(const uint64_t *w, size_t n, uint64_t tag, vkcc_rec *list) {
    if (n < VKCC_HEAD || w[0] != VKCC_MAGIC || w[1] != tag) return -1;
    size_t k = (n - VKCC_HEAD) / 2; if (k > VKCC_MAX) return -1;
    for (size_t i = 0; i < k; i++) { list[i].h = w[VKCC_HEAD + 2 * i]; list[i].kind = w[VKCC_HEAD + 2 * i + 1]; }
    return (int)k;
}
// What to do with shader h. *left: the starts it is still left out for, this one included (0: not left out); *retry: 1 = it was left out and is tried again now
static inline enum vkcc_act vkcc_action(const vkcc_rec *list, int n, uint64_t h, int *left, int *retry) {
    int crash = 0, plain = 0, starts = 0; *left = 0; *retry = 0;
    for (int i = 0; i < n; i++) {
        if (list[i].kind == VKCC_START) { starts++; continue; }
        if (list[i].h != h) continue;
        if (list[i].kind == VKCC_CRASH) crash++;
        else if (list[i].kind == VKCC_CRASH_PLAIN) { plain++; starts = 0; }
        else if (list[i].kind == VKCC_WORKED) plain = 0;
    }
    if (!plain) return crash ? VKCC_PLAIN : VKCC_NORMAL;
    int need = VKCC_STARTS << (plain > 4 ? 3 : plain - 1);
    if (starts < need) { *left = need - starts; return VKCC_SKIP; }
    *retry = 1; return VKCC_PLAIN;
}
// Whether this start leaves any shader out: then a START record is added, after the records were read
static inline int vkcc_any_skip(const vkcc_rec *list, int n) {
    int l, r; for (int i = 0; i < n; i++) if (list[i].kind == VKCC_CRASH_PLAIN && vkcc_action(list, n, list[i].h, &l, &r) == VKCC_SKIP) return 1;
    return 0;
}
#endif
