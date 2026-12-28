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
// The file starts with a tag of the app's build and the driver: another of either starts it empty, so a fixed shader or driver gets its try
#ifndef VKA_PSOCRASH_H
#define VKA_PSOCRASH_H
#include <stddef.h>
#include <stdint.h>

#define VKPX_MAGIC 0x3148535243504e50ull   // "PNPCRSH1"
enum { VKPX_MAX = 256, VKPX_HEAD = 2 };    // crashes read at most; the header's words: magic, tag
enum vkpx_act { VKPX_NORMAL, VKPX_PLAIN, VKPX_SKIP };

#define VKPX_SEED 0xcbf29ce484222325ull
static inline uint64_t vkpx_hash(uint64_t h, const void *p, size_t n) {   // FNV-1a
    const uint8_t *b = (const uint8_t *)p;
    for (size_t i = 0; i < n; i++) h = (h ^ b[i]) * 0x100000001b3ull;
    return h;
}
// w: the file's n whole words. The crashes in it (list, room for VKPX_MAX), or -1: no file of this build and driver, start it again
static inline int vkpx_load(const uint64_t *w, size_t n, uint64_t tag, uint64_t *list) {
    if (n < VKPX_HEAD || w[0] != VKPX_MAGIC || w[1] != tag) return -1;
    size_t k = n - VKPX_HEAD; if (k > VKPX_MAX) k = VKPX_MAX;
    for (size_t i = 0; i < k; i++) list[i] = w[VKPX_HEAD + i];
    return (int)k;
}
// retry: a pipeline found once gets its try without optimization
static inline enum vkpx_act vkpx_action(const uint64_t *list, int n, uint64_t h, int retry) {
    int c = 0; for (int i = 0; i < n; i++) c += list[i] == h;
    return c == 0 ? VKPX_NORMAL : c == 1 && retry ? VKPX_PLAIN : VKPX_SKIP;
}
#endif
