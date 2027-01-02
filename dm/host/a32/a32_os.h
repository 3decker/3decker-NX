/* What Horizon's kernel gives a 32-bit process, where it differs from the 64-bit host: the memory svcs and GetInfo's
   region ids over regions below 4 GB, the counter read the 32-bit SDK does with mrrc, ThreadLocalRegions in guest
   memory. Every other svc goes to the host's 64-bit handler through the AArch32 convention table (a32_svcabi.h). */
#pragma once
#include "a32_rt.h"
#include "a32_mem.h"

typedef struct a32_os {
    a32_rt *rt;
    uint32_t heap_lo, heap_max, heap_size;   /* heap region: reserved heap_max, committed heap_size (SetHeapSize) */
    uint32_t far_lo, far_size;               /* 3DECKER-NX: a block of the game's heap memory outside the heap region (DM_A32_POOL_OUT); QueryMemory answers it as heap. 0: none */
    uint32_t heap_taken;                     /* 3DECKER-NX: taken from the heap region's top for the host (a32_os_heap_take); heap_max is what is left */
    uint32_t heap_told;                      /* 3DECKER-NX: the game has asked where the heap region is, or how large (GetInfo 4, 5): it cannot be moved any more */
    uint32_t stack_lo, stack_size;           /* stack region (MapMemory destinations) */
    uint32_t alias_lo, alias_size;
    uint32_t tlr_lo, tlr_next, tlr_end;      /* ThreadLocalRegion pool */
    uint32_t mapped_n;
    struct { uint32_t dst, src, size; } mapped[256];   /* MapMemory'd ranges (stack region) */
} a32_os;

/* 3DECKER-NX: asked before a game is told that its first heap does not fit (SetHeapSize, want bytes), while nothing of it is placed yet: no heap set and the region's place never told.
   1: the region was moved (heap_lo, heap_max) and the game is served; 0: refused as before. Never called for a request that fits. NULL: none */
extern int (*a32_os_heap_short)(a32_os *os, uint32_t want);
int a32_os_init(a32_os *os, a32_rt *rt, uint32_t heap_max, uint32_t stack_size, uint32_t alias_size);
/* serves svc #num from c's registers: 1 if served (results in c), 0 if neither the OS layer nor the host knows it */
int a32_os_svc(a32_os *os, a32_ctx *c, uint32_t num);
/* 3DECKER-NX: an SDK 0 game's sdk places thread stacks between fixed bounds (../guest_layout.h guest_legacy_stack32) where the host has no stack region: they become the
   host's region. Returns how many places in the sdk's image held them. Called once, when a MapMemory first asks for an address outside the region */
int a32_os_legacy_stack(a32_os *os);
/* serves an instruction the translator left (the word at c->next_pc): 1 and c->next_pc advanced, or 0 */
int a32_os_undef(a32_os *os, a32_ctx *c, uint32_t word);
/* 3DECKER-NX: the top of the heap region for the host's own memory below 4 GB, when no free range has room: at least size bytes (at least min, whole 2 MB
   blocks; *got of them), without access. Only once the game has set its heap, and only above it: heap_max (what GetInfo and SetHeapSize go by) shrinks. 0 if not */
uint32_t a32_os_heap_take(a32_os *os, uint32_t size, uint32_t min, uint32_t *got);
/* a new ThreadLocalRegion (0x200 bytes, zero) in guest memory: its address, 0 if the pool is full */
uint32_t a32_os_tlr_new(a32_os *os);
