// 3DECKER-NX: CPU maps the driver leaves behind (vka_mem.c orphan_probe and orphan_drop; DM_VK_MAP_ORPHANS=0: off), free of Vulkan so the unit test
// (dm/host/tests/t_android_orphan.c) runs the same code.
// A placement copies the pool's bytes through a map made where the driver likes (P), unmaps it, and maps the memory placed at the pool's address (L). Qualcomm's driver for the
// Adreno 840 (compiler E031.50.19.27 / .29) keeps P mapped after vkUnmapMemory (every one of 4,735 in report 973), remembers only the last map, L, and takes only L down in
// vkFreeMemory. P then belongs to nobody, and a kgsl map keeps its memory: the pages stay resident after the free. Demon Slayer: The Hinokami Chronicles 2, whose pools come and
// go, reached 7.9 GB of driver maps for 582 MiB of pools alive (reports 973, 974, 1026), about the sum of every placement it had made.
// Nothing is unmapped on a guess: P goes only when the driver was seen, at the device's start, to leave the very same map standing after the free, at each probe size, and
// only after the segment's own free. A map still standing cannot have been given to anybody else, so no other mapping can be at P
#ifndef VKA_ORPHAN_H
#define VKA_ORPHAN_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "vka_mapbudget.h"

enum { VKOR_LINE = 256, VKOR_ROUNDS = 3 };
static const size_t vkor_sizes[VKOR_ROUNDS] = {64u << 10, 1u << 20, 5u << 20};   // (small, a usual pool, and one that is no power of two)

// Whether a line of /proc/self/maps is the GPU kernel driver's map of exactly [p, p + n): not part of a larger one (a sub-allocation: unmapping it would hit its neighbours)
static inline int vkor_exact(const char *ln, uint64_t p, uint64_t n) {
    uint64_t lo, hi; char pm[5]; const char *nm; size_t nl, len = strcspn(ln, "\n");
    if (!vkmb_fields(ln, len, &lo, &hi, pm, &nm, &nl) || lo != p || hi != p + n) return 0;
    for (size_t i = 0; i + 4 <= nl; i++) if (!memcmp(nm + i, "kgsl", 4)) return 1;
    return 0;
}
// One probe round: the line at P after vkUnmapMemory, and after the placed map and vkFreeMemory (empty = nothing there). 1 = the driver left the map behind: the same
// map of the same allocation (the offset field names it) both times
static inline int vkor_left(const char *unmapped, const char *freed, uint64_t p, uint64_t n) {
    return vkor_exact(unmapped, p, n) && vkor_exact(freed, p, n) && !strcmp(unmapped, freed);
}
// Which drops read /proc/self/maps first (milliseconds with 20,000 maps): the first 8, one in 256, and each larger than every size seen to be left behind so far (proven: the
// largest probe size, then the largest map a check found standing). Were a driver to take P down at large sizes only, the address could be somebody else's by the drop
static inline int vkor_check_due(uint64_t k, size_t n, size_t proven) { return k < 8 || !(k & 255) || n > proven; }
#endif
