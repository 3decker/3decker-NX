/* Guest regions of a 32-bit game: free ranges below 4 GB of the running process (from /proc/self/maps), reserved
   with MAP_FIXED_NOREPLACE so nothing already there is touched. Guest address == host address. */
#pragma once
#include <stddef.h>
#include <stdint.h>

#define A32_MEM_FLOOR 0x01000000u   /* never below 16 MB */

typedef struct a32_gap { uint32_t lo, hi; } a32_gap;
/* the free ranges below 4 GB, largest first; returns how many (at most max) */
int a32_mem_gaps(a32_gap *out, int max);
/* reserves size bytes (no access, no memory committed) aligned to align in the smallest range that fits (the largest stays whole for the heap); 0 if none */
uint32_t a32_mem_reserve(uint32_t size, uint32_t align);
/* Android's runtime keeps one page without access here for its own debugging ("Sentinel fault page", Runtime::Init) and runs on without it when the address is taken.
   It cuts the largest free range below 4 GB in two. Given back if it is that page: 1, else 0 */
#define A32_ART_SENTINEL 0xEBAD6000u
int a32_mem_drop_sentinel(void);
/* Android's runtime reserves its "free list large object space" (512 MB on phones whose dalvik.vm.heapsize is 512m) and fills it from the bottom. Takes the upper part of it
   when the largest free range below 4 GB starts where it ends: up to want bytes, at most half of the space (the rest stays for the runtime), only pages never touched,
   in steps of 2 MB. Returns the bytes taken, 0 when fewer than min would be. why (may be NULL) gets the reason when nothing or less than want was taken, "" otherwise */
uint32_t a32_mem_take_los(uint32_t want, uint32_t min, char *why, size_t why_size);
/* 3DECKER-NX: Android's runtime (concurrent copying collector, Android 8 to 13) reserves its "main space (region space)", twice dalvik.vm.heapsize: 1,024 MB on a 512m phone,
   1,536 MB on a 768m one. For an app without android:largeHeap ActivityThread has it cut to twice the growth limit (RegionSpace::ClampGrowthLimit unmaps the rest); ours asks for the
   large heap (launcher and Prepare), so the ":game" process keeps all of it. The runtime takes regions from the lowest free one up (RegionSpace::AllocateRegion), so the end of the
   space is used only by a Java heap of hundreds of MB. This finds what lies past the first keep bytes of it: 1 with [*lo, *hi), 0 when there is no such space (another collector),
   it is not much larger, or a page there was ever touched or pagemap cannot tell; why (may be NULL) gets which. Nothing is given back yet: a32_mem_give_back does that */
#define A32_ART_KEEP 0x20000000u   /* 512 MB: what the runtime's own cut leaves with a 256 MB growth limit */
int a32_mem_region_tail(uint32_t keep, uint32_t *lo, uint32_t *hi, const char **why);
int a32_mem_give_back(uint32_t lo, uint32_t hi);   /* unmaps it; 1 on success */
/* the largest range left when the n free ranges of f (any order; changed) are joined where they touch: what the largest free range would be with others given back too */
uint32_t a32_mem_largest_joined(a32_gap *f, int n);
/* 3DECKER-NX: what the largest free range would be once m blocks of sizes[] (64 KB aligned) are reserved as a32_mem_reserve does, with page (the runtime's sentinel page, not free
   in f) given back before them (first) or after them. A block put right behind the page before it is given back cuts the range in two for good. 0: one does not fit, or
   n + m > A32_AFTER_MAX. Changes nothing */
enum { A32_AFTER_MAX = 260 };
uint32_t a32_mem_largest_after(const a32_gap *f, int n, a32_gap page, int first, const uint32_t *sizes, int m);
int a32_mem_has_sentinel(void);   /* the runtime's page of a32_mem_drop_sentinel is there */
/* 3DECKER-NX: how many bytes of [lo, lo + size) were ever touched: pages in memory or swapped out (/proc/self/pagemap bits 63 and 62; *how 1), or without pagemap only
   the pages in memory (mincore; *how 0). For DM_A32_HEAP_LOG: how much of each of a game's heaps it used */
uint64_t a32_mem_touched(uint32_t lo, uint32_t size, int *how);
/* gives a reserved range the access prot (PROT_*); 0 on success */
int a32_mem_commit(uint32_t addr, uint32_t size, int prot);
