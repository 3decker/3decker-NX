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
/* 3DECKER-NX: how many bytes of [lo, lo + size) were ever touched: pages in memory or swapped out (/proc/self/pagemap bits 63 and 62; *how 1), or without pagemap only
   the pages in memory (mincore; *how 0). For DM_A32_HEAP_LOG: how much of each of a game's heaps it used */
uint64_t a32_mem_touched(uint32_t lo, uint32_t size, int *how);
/* gives a reserved range the access prot (PROT_*); 0 on success */
int a32_mem_commit(uint32_t addr, uint32_t size, int prot);
