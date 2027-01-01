// 3DECKER-NX: a table of this host with room for want entries. A realloc that failed used to be written to unchecked: the old table was lost and the next entry went through a null
// pointer, so a phone out of memory (or of memory maps: vm.max_map_count) closed the game with no line that says why. 1 = there is room; 0 = there is none, the table, its entries
// and *cap as they were, and the caller leaves the entry out. vka_grow_must is for the tables whose entry cannot be left out (what runs when a submission is done): it stops the
// game with the reason in the log. list: the address of the table's pointer (test: dm/tools/tests/test_vk_grow.py)
#pragma once
#include <stdlib.h>
#include <string.h>
#ifndef VKA_GROW_REALLOC
#define VKA_GROW_REALLOC realloc
#endif
#ifndef VKA_GROW_RED
#define VKA_GROW_RED(what, n, size) do { static _Atomic unsigned said_; if (atomic_fetch_add(&said_, 1) < 8) VRED("no memory for the table of %s (%d entries of %zu bytes): entries are left out", what, n, size); } while (0)
#endif
static inline int vka_grow(void *list, int *cap, int want, int first, size_t size, const char *what) {
    if (want <= *cap) return 1;
    int n = *cap ? *cap : first; while (n < want) n *= 2;
    void *old; memcpy(&old, list, sizeof old);
    void *p = VKA_GROW_REALLOC(old, (size_t)n * size);
    if (!p) { VKA_GROW_RED(what, n, size); return 0; }
    memcpy(list, &p, sizeof p); *cap = n; return 1;
}
// The same with what was added set to zero (a registry by ID, whose *cap is also how many IDs it answers for)
static inline int vka_grow0(void *list, int *cap, int want, int first, size_t size, const char *what) {
    int had = *cap; if (!vka_grow(list, cap, want, first, size, what)) return 0;
    if (*cap > had) { char *p; memcpy(&p, list, sizeof p); memset(p + (size_t)had * size, 0, (size_t)(*cap - had) * size); }
    return 1;
}
#define vka_grow_must(list, cap, want, first, size, what) do { if (!vka_grow(list, cap, want, first, size, what)) die("no memory for the table of %s", what); } while (0)
