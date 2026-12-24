// Which cores the replay's threads may use (DM_VK_CORES, vka_worker.c). Plain arithmetic on CPU masks (host/tests/t_android_cores.c)
#pragma once
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
enum { VKC_BG_OFF_PRIME = 1, VKC_REPLAY_PRIME = 2 };                    // DM_VK_CORES, by bit
enum { VKC_OTHER, VKC_BG, VKC_REPLAY, VKC_ENC };                       // a thread's role
static inline int vkc_role(const char *comm) {
    static const char *const bg[] = {"vk-psopt", "vk-psoasync", "vk-pslib", "vk-prewarm", "vk-programs"};
    for (unsigned i = 0; i < sizeof bg / sizeof *bg; i++) if (!strcmp(comm, bg[i])) return VKC_BG;
    return !strcmp(comm, "vk-replay") ? VKC_REPLAY : !strcmp(comm, "vk-enc") ? VKC_ENC : VKC_OTHER;
}
// The fastest cores: those of the highest capacity (or clock), when they are at most half of all; 0: no such cores, or one not known
static inline uint32_t vkc_prime(const unsigned *cap, int n) {
    unsigned hi = 0; uint32_t m = 0; int k = 0;
    for (int i = 0; i < n; i++) { if (!cap[i]) return 0; if (cap[i] > hi) hi = cap[i]; }
    for (int i = 0; i < n; i++) if (cap[i] == hi) { m |= 1u << i; k++; }
    return k * 2 <= n ? m : 0;
}
// The cores a thread may use: all of the process's when nothing asks otherwise, or when what is asked would leave it none
static inline uint32_t vkc_mask(int role, int bits, uint32_t all, uint32_t prime) {
    uint32_t m = all;
    if (role == VKC_BG && (bits & VKC_BG_OFF_PRIME)) m = all & ~prime;
    else if (role == VKC_REPLAY && (bits & VKC_REPLAY_PRIME)) m = all & prime;
    else if (role == VKC_ENC && (bits & VKC_REPLAY_PRIME)) m = all & ~prime;
    return m && prime ? m : all;
}
// /proc/<pid>/task/<tid>/stat: the name, the CPU time in ticks and the core it last ran on; 0 = not read
static inline int vkc_stat(const char *b, char comm[16], uint64_t *ticks, int *cpu) {
    const char *o = strchr(b, '('), *c = strrchr(b, ')'); if (!o || !c || c < o) return 0;
    size_t n = (size_t)(c - o - 1); if (n > 15) n = 15; memcpy(comm, o + 1, n); comm[n] = 0;
    const char *p = c + 1; uint64_t v[40] = {0}; int f = 3;   // field 3 (the state) comes next
    while (*p == ' ') p++;
    while (*p && *p != ' ') p++;
    for (f = 4; f <= 39 && *p; f++) { char *e; v[f] = (uint64_t)strtoll(p, &e, 10); if (e == p) return 0; p = e; }
    if (f <= 39) return 0;
    *ticks = v[14] + v[15]; *cpu = (int)v[39]; return 1;
}
