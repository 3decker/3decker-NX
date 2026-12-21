/* 3DECKER-NX: the host's own memory below 4 GB for a 32-bit game: the host stacks of the threads that run the game's code (host functions hand pointers
   to their locals to the game's functions), the main thread's, the movie player's input buffers. The heap takes almost all of the low 4 GB, so what is
   left is scarce: blocks of any size are given back and reused (split, merged with their neighbours), each with one guard page below it, and their pages
   are dropped while unused. More room comes from free ranges below 4 GB (reserve), then from the top of the heap region the game has not committed
   (heap_top: a32_os_heap_take). Pikmin 3 Deluxe died with "no room below 4 GB for a thread's stack" when a save was made (reports #80, #115, #116):
   8 MB main stack + 16 MB of movie buffers + about 20 threads of 1 MB did not fit in the ~30 MB the 2016 MB heap left, while the game had set a heap of
   about 1.6 GB only. */
#pragma once
#include <pthread.h>
#include <stdint.h>

enum { A32_LOW_FREE_MAX = 256 };
typedef struct a32_low_stats {
    uint32_t reserved, reserved_n;   /* bytes and pieces from free ranges below 4 GB */
    uint32_t from_heap, from_heap_n; /* bytes and pieces from the top of the heap region */
    uint32_t used, used_n, peak;     /* bytes in blocks given out (guard pages included), how many blocks, the most ever */
    uint32_t free_total, free_largest, free_n;   /* the pool: bytes, the largest range, ranges */
    uint32_t fails;                  /* requests nothing could serve */
} a32_low_stats;

typedef struct a32_low {
    pthread_mutex_t mu;
    uint32_t page;
    uint32_t chunk;                  /* reserved at least this much at a time (fewer, larger pieces), if a range has room */
    uint32_t (*reserve)(uint32_t size);                  /* a range of size bytes without access below 4 GB; 0 if none */
    uint32_t (*heap_top)(uint32_t size, uint32_t *got);  /* at least size bytes without access (*got of them); 0 if none */
    struct { uint32_t lo, hi; } free[A32_LOW_FREE_MAX];  /* sorted by lo, never adjacent (merged) */
    int nfree;
    a32_low_stats st;
} a32_low;

/* page: the host's page size; chunk: the least to reserve at a time (a multiple of page) */
void a32_low_init(a32_low *l, uint32_t page, uint32_t chunk, uint32_t (*reserve)(uint32_t), uint32_t (*heap_top)(uint32_t, uint32_t *));
/* size bytes (rounded to pages) readable and writable, below 4 GB, a page without access below them; NULL if there is no room anywhere */
void *a32_low_get(a32_low *l, size_t size);
/* gives back a block a32_low_get gave, with the size asked for: its pages are dropped, its range is reused */
void a32_low_put(a32_low *l, void *p, size_t size);
a32_low_stats a32_low_stats_get(a32_low *l);
