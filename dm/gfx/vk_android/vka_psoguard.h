// PEANUTS: the preparing step guard (vka_psoguard.h)
// The preparing step's guard (vka_pso.c pp_prepare), free of Vulkan so the unit tests (dm/host/tests/t_android_psoguard.c) can check it.
// One program's compile in the driver can take the process from 1 GB to 8 GB in seconds (Super Mario Odyssey's program 5641 on 12 GB Adreno 740 phones), and nothing
// in the process can end a compile once it has started: the low-memory killer ends the game first, and the next start resumes at the same program. So:
//  - before a thread compiles a program it writes the program's hash in its slot of a small file (<parts cache>.inflight) and clears the slot when the compile is done.
//    A slot still set at the next start is a program the last run was in when it ended: it goes into a list of programs the step leaves out (<parts cache>.skip, per
//    driver as the parts cache is), and the step goes on without it (the game compiles it at its first draw, as without the step);
//  - before each program the step checks MemAvailable, and stops (Play anyway) under a floor, so that the programs after a heavy one do not start on a phone that
//    has nothing left.
#ifndef VKA_PSOGUARD_H
#define VKA_PSOGUARD_H
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { VKPG_SLOTS = 8,            // the step's threads at most (PP_MAXT)
       VKPG_SKIP_MAX = 256,       // programs left out at most (more would hide a step that fails for another reason)
       VKPG_MIN_AVAIL_MB = 1024 };// default floor of MemAvailable (DM_VK_PSO_PREP_MIN_AVAIL_MB; 0 = no check)
#define VKPG_MAGIC 0x3147505053504e50ull   // "PNPSPG1"-like tag of both files

// The in-flight file: magic, then one hash a slot
typedef struct { uint64_t magic; uint64_t slot[VKPG_SLOTS]; } vkpg_inflight;
// The skip file: magic, count, hashes
static inline int vkpg_has(const uint64_t *list, size_t n, uint64_t h) {
    for (size_t i = 0; i < n; i++) if (list[i] == h) return 1;
    return 0;
}
// Adds the slots still set in f to list (n entries, room for VKPG_SKIP_MAX); returns the new count and how many were new in *added. A file with another magic holds nothing
static inline size_t vkpg_absorb(const vkpg_inflight *f, uint64_t *list, size_t n, size_t *added) {
    size_t a = 0;
    if (f && f->magic == VKPG_MAGIC)
        for (int i = 0; i < VKPG_SLOTS; i++) if (f->slot[i] && !vkpg_has(list, n, f->slot[i]) && n < VKPG_SKIP_MAX) { list[n++] = f->slot[i]; a++; }
    if (added) *added = a;
    return n;
}
// A driver compile already in progress cannot be stopped by the memory floor below. For games where
// compiling unused programs exhausts memory, use the same draw-miss list as on a low-memory device.
// An explicit DM_VK_PSO_PREP=2 still forces the full lists.
static inline int vkpg_prep_full(uint64_t ram_mb, int prep, int draw_only) {
    return prep >= 2 || (!draw_only && ram_mb >= 10000);
}
// 3DECKER-NX: a parts cache made with the profile's whole list, read by a start that leaves the list out (DM_VK_PSO_DRAW_ONLY=1, stamped pairs_done > 0): it would be kept as
// another list's parts and fill the same memory as before, so it starts empty once and only the learned programs are made again
static inline int vkpg_list_dropped(int full, int draw_only, uint32_t stamped_pairs) { return !full && draw_only && stamped_pairs > 0; }
// 3DECKER-NX: the parts cache's size. The driver's parts are 20-30 KB a program, the file is read whole at every start, and one of VKPG_PARTS_READ_MB or more is not read at
// all, so a list that needs more than that never ends: Metroid Prime 4's 129,972 programs (a player's log, Turnip, 16 GB) wrote 714 MB for the first 30,280, the process
// ended soon after, a later run took the file to 1103 MiB, and the start after that read none of it and began at the first program again. So, measured at each save:
//  - a list that does not fit in a file that is read (at the rate of the last programs) ends at the budget (DM_VK_PSO_PREP_BUDGET_MB; 0 = no budget): the stamp says so
//    and the later starts leave the rest of the profile's list to the draws. A list that fits is not cut, whatever its size;
//  - any list ends at VKPG_PARTS_STOP_MB, with room for what is made until the next save.
// The budget is about half of the programs that run had made when it ended, and under DM_VK_PSO_PARTS_KEEP_MB, so an app update keeps the file
enum { VKPG_PARTS_READ_MB = 1024, VKPG_PARTS_STOP_MB = 896, VKPG_PARTS_BUDGET_MB = 384, VKPG_PREP_MAPS_PCT = 75 };
// 1 = end the step: bytes in the cache, per bytes for each new program, left programs to go
static inline int vkpg_parts_stop(uint64_t bytes, uint64_t per, uint64_t left, uint64_t budget_mb) {
    if (!left) return 0;
    if (bytes >= (uint64_t)VKPG_PARTS_STOP_MB << 20) return 1;
    return budget_mb && bytes >= budget_mb << 20 && bytes + per * left >= (uint64_t)VKPG_PARTS_READ_MB << 20;
}
// How long until the next save (ns): every, or less when at the last interval's rate (grew bytes in took ns) the cache would by then be past the budget that ends the
// step (left programs of per bytes do not fit: the count shown ends where the step does), or past what a start reads (64 MiB kept for the programs in progress; 30 s at least)
static inline uint64_t vkpg_parts_wait(uint64_t bytes, uint64_t per, uint64_t left, uint64_t grew, uint64_t took, uint64_t every, uint64_t budget_mb) {
    uint64_t b = budget_mb << 20, top = (uint64_t)(VKPG_PARTS_READ_MB - 64) << 20, min = 30000000000ull;
    if (bytes < b && bytes + per * left >= (uint64_t)VKPG_PARTS_READ_MB << 20) { top = b; min = 1000000000ull; }
    if (!grew || !took) return every;
    double w = 1e9 + (bytes < top ? (double)(top - bytes) / (double)grew * (double)took : 0);
    if (w >= (double)every) return every;
    return w < (double)min ? (every < min ? every : min) : (uint64_t)w;
}
// The count the launcher shows as the step's end: total, or where the budget will end it when the list is far from fitting (half as much again as a file may hold: a
// list near the limit may still fit, as the parts of later programs are smaller)
static inline uint32_t vkpg_parts_total(uint64_t bytes, uint64_t per, uint32_t done, uint32_t total, uint64_t budget_mb) {
    uint64_t b = budget_mb << 20;
    if (!per || !b || done >= total || bytes + per * (total - done) < ((uint64_t)VKPG_PARTS_READ_MB << 20) / 2 * 3) return total;
    uint64_t n = done + (bytes < b ? (b - bytes) / per : 0) + 1;
    return n < total ? (uint32_t)n : total;
}
// 1 = end the step: the process's memory maps (count of max; max <= 0 or count < 0 = not known) are at pct of vm.max_map_count or more (0 = no check). The driver's
// compiles leave maps behind (vka_psogate.h), and past the limit any allocation of the process fails: a thread of the step in the driver ends it with an abort
static inline int vkpg_maps_full(long count, long max, int pct) { return pct > 0 && max > 0 && count >= 0 && count * 100 >= (long)pct * max; }
// How long until the maps are counted again (ns): 0.2 s while they climb (1000 or more since the last count was; one step went from 5,306 to 63,064 maps in 1.56 s, PEANUTS #2637),
// else 20 times what this count took, 0.2 to 2 s. was or now < 0: not known
static inline uint64_t vkpg_maps_wait(long was, long now, uint64_t took_ns) {
    const uint64_t lo = 200000000ull, hi = 2000000000ull;
    if (was >= 0 && now >= 0 && now - was >= 1000) return lo;
    return took_ns >= hi / 20 ? hi : took_ns * 20 < lo ? lo : took_ns * 20;
}
// 3DECKER-NX: a list of more than VKPG_RECORDED_FIRST programs may end at the budget above before its last one, and the programs of real play (vk_programs.bin, then the
// recorded ones of pso_manifest.tsv) come after the pairs, which are often only the shader files' own pairing. So in such a list they go first: list holds pairs records
// of size bytes, then rec more. 1 when it was changed (the stamp's list hash must then differ). A shorter list keeps its order, and with it what is already prepared
enum { VKPG_RECORDED_FIRST = 30000 };
static inline int vkpg_recorded_first(void *list, size_t size, size_t pairs, size_t rec) {
    if (!rec || !pairs || pairs + rec <= VKPG_RECORDED_FIRST) return 0;
    uint8_t *l = (uint8_t *)list; void *t = malloc(rec * size);
    if (!t) return 0;
    memcpy(t, l + pairs * size, rec * size); memmove(l + rec * size, l, pairs * size); memcpy(l, t, rec * size);
    free(t);
    return 1;
}
// 3DECKER-NX: a program left out from the first start, before any run was killed in it. Turnip's compiler needs memory far out of proportion to a very large shader:
// Super Mario Odyssey's pixel shader 007d7e411ef14ebd (3.3 MB of SPIR-V, 9,600 blocks) took 7.6 GB in Mesa's own compiler (a PC build for the Adreno 750), and 1.06 GB with
// a smaller register allocator. The largest of its other 27,983 shaders is 0.24 MB and took 11 MB, so a module of VKPG_BIG_BYTES or more is far above any normal one.
// 3decker's driver names its fix in driverInfo (VKPG_MEM_MARK) and compiles them all; other drivers than Turnip are not known to need this
#define VKPG_MEM_MARK "[ir3-mem]"
enum { VKPG_BIG_BYTES = 1 << 20 };
static inline int vkpg_big_driver(int turnip, const char *driver_info, int on) { return on && turnip && !(driver_info && strstr(driver_info, VKPG_MEM_MARK)); }
// bytes: the program's largest module, 0 = not known
static inline int vkpg_big(int big_driver, uint64_t bytes) { return big_driver && bytes >= VKPG_BIG_BYTES; }
// 1 = stop the step: MemAvailable (MiB; 0 = not known) is under the floor (0 = no check)
static inline int vkpg_low_mem(uint64_t avail_mb, uint64_t floor_mb) { return floor_mb && avail_mb && avail_mb < floor_mb; }
// 3DECKER-NX: the background thread that prepares programs while the game runs (vka_pso.c pf_main) has the same guard: a program a run was killed in is left to the draws,
// and with little memory or most of the process's memory maps in use it makes none for now. Peanuts Native #4050 (marcinsz89, GPL-3.0)
enum vkpg_pf_action { VKPG_PF_RUN, VKPG_PF_SKIP, VKPG_PF_STOP };
static inline enum vkpg_pf_action vkpg_pf_check(const uint64_t *skip, size_t nskip, uint64_t h, uint64_t avail_mb, uint64_t floor_mb, int maps_full) {
    if (vkpg_low_mem(avail_mb, floor_mb) || maps_full) return VKPG_PF_STOP;
    return nskip && vkpg_has(skip, nskip, h) ? VKPG_PF_SKIP : VKPG_PF_RUN;
}

// The ordinary list leaves one worker below the parallel threshold. That worker, like the single compute
// warmer, needs half the threshold. On a driver that only warms learned keys the full floor still applies.
enum vkpg_warm_action { VKPG_WARM_RUN, VKPG_WARM_WAIT, VKPG_WARM_STOP };
static inline enum vkpg_warm_action vkpg_warm_memory(uint64_t avail_mb, uint32_t mem_mb, int first, int learned_only) {
    if (!vkpg_low_mem(avail_mb, mem_mb)) return VKPG_WARM_RUN;
    if (learned_only || avail_mb < mem_mb / 2) return VKPG_WARM_STOP;
    return first ? VKPG_WARM_RUN : VKPG_WARM_WAIT;
}

#endif
