// 3DECKER-NX: the table of registered textures (vka_tex.c g_treg, by texture ID) without the memory of IDs nobody registered. After asterwake 428730d2 (Link-248), GPL-3.0.
// A high ID used to clear the table up to the next power of two, and every walk read all of it, so the gaps between descriptor pools were resident memory for good. Now its address
// range is reserved once (1M IDs, no memory until written) and the walks skip the groups of 256 IDs that were never registered. The IDs and their order are the same.
// No address range for it: the table grows as before (vka_grow0; a failed growth keeps the old table). The caller holds g_tmu
#pragma once
#include <stdint.h>
#include <sys/mman.h>
#include "vka_grow.h"
enum { TREG_IDS = 1 << 20, TREG_PAGE = 256 };
static uint8_t g_treg_gap[TREG_IDS / TREG_PAGE];   // 1: no ID of the group was registered yet
#ifndef VKA_TREG_MMAP
#define VKA_TREG_MMAP mmap
#endif
// Room for id (under TREG_IDS) in the table at *list of *count entries, a power of two from 1024. 0: none, all as it was
static inline int treg_grow(void *list, int *count, int id, size_t size) {
    static int reserved; int had = *count;
    if (id < had) return 1;
    if (!had) {
        void *p = VKA_TREG_MMAP(NULL, TREG_IDS * size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
        if (p != MAP_FAILED) { memcpy(list, &p, sizeof p); reserved = 1; }
    }
    if (reserved) { int n = had ? had : 1024; while (n <= id) n *= 2; *count = n; }
    else if (!vka_grow0(list, count, id + 1, 1024, size, "registered textures")) return 0;
    memset(g_treg_gap + had / TREG_PAGE, 1, (size_t)(*count - had) / TREG_PAGE);
    return 1;
}
// The next run of groups with registrations from id on: its first ID (0 is reserved), its end in *end
static inline int treg_range(int id, int count, int *end) {
    while (id < count && g_treg_gap[id / TREG_PAGE]) id += TREG_PAGE;
    int past = id; while (past < count && !g_treg_gap[past / TREG_PAGE]) past += TREG_PAGE;
    *end = past < count ? past : count;
    return id ? id : 1;
}
// for (int id = 1; id < g_ntreg; id++) without the gaps. A break ends the whole walk (it leaves id short of its run's end)
#define TREG_EACH(id) for (int id = 0, id##_end = 0; id == id##_end && id < g_ntreg; ) for (id = treg_range(id, g_ntreg, &id##_end); id < id##_end; id++)
