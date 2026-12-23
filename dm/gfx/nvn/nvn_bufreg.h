// The live NVNbuffer objects by the address of the object (hle_nvn.c, nvn_buf_span): what each covers in GPU memory, put / removed / found by object in O(1).
// Everything about an entry is kept here, on the host's side: the guest's objects are only a key, never read or written. A game may free or reuse a buffer object's memory without
// nvnBufferFinalize (a resource file with its buffer objects inside, unloaded as a whole), so an entry can outlive its object. The registry used to keep each entry's slot in the
// object (+0x10) and, when a removal moved the last entry into the freed slot, wrote the new slot there: 4 bytes into whatever the game had put in that memory since. Breath of the
// Wild's reused model memory got a name pointer 0x4000002916 so (the slot 0x2914 over the low half; the game reads the name at + 2) and crashed at the end of a shrine.
// No locking: the caller holds its own. Unit test: tests/t_bufreg.c.
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include "nvn_hmap.h"

typedef struct { uint64_t obj, addr, size; } nvn_bufreg_ent;
typedef struct { nvn_bufreg_ent *e; int n, cap; nvn_hmap by; } nvn_bufreg;   // by: object address -> slot + 1; {0} is an empty registry

static inline int nvn_bufreg_find(const nvn_bufreg *r, const void *obj) { uint64_t k = (uint64_t)(uintptr_t)obj; return r->by.klen ? (int)(uintptr_t)nvn_hm_get(&r->by, &k) - 1 : -1; }
// Returns 1 when the registry changed, 0 when the object was there with the same range already (or there is no memory for it)
static inline int nvn_bufreg_put(nvn_bufreg *r, const void *obj, uint64_t addr, uint64_t size) {
    uint64_t k = (uint64_t)(uintptr_t)obj; int i = nvn_bufreg_find(r, obj);
    if (i >= 0) {
        if (r->e[i].addr == addr && r->e[i].size == size) return 0;
        r->e[i].addr = addr; r->e[i].size = size; return 1;
    }
    if (r->n == r->cap) {
        int nc = r->cap ? r->cap * 2 : 256; nvn_bufreg_ent *np = realloc(r->e, (size_t)nc * sizeof *np);
        if (!np) return 0;
        r->e = np; r->cap = nc;
    }
    if (!r->by.klen) nvn_hm_init(&r->by, 8);
    r->e[r->n++] = (nvn_bufreg_ent){k, addr, size};
    nvn_hm_put(&r->by, &k, (void *)(uintptr_t)r->n);
    return 1;
}
// Returns 1 when the object was there. The last entry takes the freed slot
static inline int nvn_bufreg_del(nvn_bufreg *r, const void *obj) {
    uint64_t k = (uint64_t)(uintptr_t)obj; int i = nvn_bufreg_find(r, obj);
    if (i < 0) return 0;
    nvn_hm_del(&r->by, &k);
    if (i != --r->n) { r->e[i] = r->e[r->n]; nvn_hm_put(&r->by, &r->e[i].obj, (void *)(uintptr_t)(i + 1)); }
    return 1;
}
