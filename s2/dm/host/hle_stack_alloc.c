// Thread and fiber stacks when the stack region is crowded. The SDK moves each stack to a random place there: AddressSpaceAllocator[Base]::AllocateSpace tries 512 addresses through
// QueryMemory and gives up, and CreateThread aborts on that. A console gives 2 GB; the host's region is the profile's mem_stack, 256 MB, and a few dozen stacks with some of 8 MB among
// them (Unity's workers) can leave no place that a random try hits, on some starts and not on others. Here the SDK tries first, so a game that finds a place keeps it, and only when it
// gives up is the first free gap taken (dm_stack_place, hle_svc.c).
// The constructor and AllocateSpace are called through the PLT in every SDK, so taking them over gives the allocator of the stack region and its guard size without knowing the
// object's layout. Other allocators, and one with forbidden regions, are left to the SDK.
// After nxnative's dm/host/hle_stack_alloc.c (seedds, MIT), which places every stack itself
#include "hle.h"

// (written out again in the HLE_FORCE lines: dm/tools/arm32_thunks.py reads names there)
#define CTOR1 "_ZN2nn2os6detail21AddressSpaceAllocatorC1Emmm"
#define CTOR2 "_ZN2nn2os6detail21AddressSpaceAllocatorC2Emmm"
#define CTOR_BASE "_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmEC2EmmmPKNS1_36AddressSpaceAllocatorForbiddenRegionEm"
#define ALLOC2 "_ZN2nn2os6detail21AddressSpaceAllocator13AllocateSpaceEmm"
#define ALLOC3 "_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmE13AllocateSpaceEmmm"
#define ALLOC4 "_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmE13AllocateSpaceEmmmPFmmE"

enum { STACK_ALLOCS = 8 };
static struct { void *self; uint64_t guard; } g_sal[STACK_ALLOCS];
static int g_nsal;
static pthread_mutex_t g_sal_mu = PTHREAD_MUTEX_INITIALIZER;
static void sal_track(void *self, uint64_t start, uint64_t end, uint64_t guard, size_t forbidden) {
    int stack = !forbidden && dm_stack_region_matches(start, end), i = 0;
    pthread_mutex_lock(&g_sal_mu);
    while (i < g_nsal && g_sal[i].self != self) i++;
    if (stack && i < STACK_ALLOCS) { g_sal[i].self = self; g_sal[i].guard = guard; if (i == g_nsal) g_nsal++; }
    else if (!stack && i < g_nsal) g_sal[i] = g_sal[--g_nsal];   // an object made again for another region
    pthread_mutex_unlock(&g_sal_mu);
}
static uint64_t sal_place(void *self, uint64_t size, uint64_t align, uint64_t off) {   // the SDK found no place
    uint64_t guard = 0; int stack = 0;
    pthread_mutex_lock(&g_sal_mu);
    for (int i = 0; i < g_nsal; i++) if (g_sal[i].self == self) { guard = g_sal[i].guard; stack = 1; }
    pthread_mutex_unlock(&g_sal_mu);
    if (!stack) return 0;
    uint64_t a = dm_stack_place(size, align, off, guard);
    static _Atomic int n; if (n++ < 8) LOG("%s[mem] thread stack of %#llx bytes: no place at random, first free gap %#llx", a ? "" : "[RED] ", (unsigned long long)size, (unsigned long long)a);
    return a;
}

static void *g_sal_fn[6]; static pthread_once_t g_sal_once = PTHREAD_ONCE_INIT;
static void sal_resolve(void) {
    static const char *const names[6] = {CTOR1, CTOR2, CTOR_BASE, ALLOC2, ALLOC3, ALLOC4};
    for (int k = 0; k < 6; k++) for (int i = 0; i < g_nmod && !g_sal_fn[k]; i++) if (!g_mod[i].nro) g_sal_fn[k] = module_sym(&g_mod[i], names[k]);
}
static void *sal_fn(int k) {
    pthread_once(&g_sal_once, sal_resolve);
    if (!g_sal_fn[k]) die("AddressSpaceAllocator: function %d not found in the SDK", k);
    return g_sal_fn[k];
}

HLE_FORCE("_ZN2nn2os6detail21AddressSpaceAllocatorC1Emmm", "the SDK's, then noted when it is the stack region's (AllocateSpace below)", void, h_sal_ctor1, void *self, uint64_t start, uint64_t end, uint64_t guard) {
    ((void (*)(void *, uint64_t, uint64_t, uint64_t))sal_fn(0))(self, start, end, guard); sal_track(self, start, end, guard, 0);
}
HLE_FORCE("_ZN2nn2os6detail21AddressSpaceAllocatorC2Emmm", "the SDK's, then noted when it is the stack region's (AllocateSpace below)", void, h_sal_ctor2, void *self, uint64_t start, uint64_t end, uint64_t guard) {
    ((void (*)(void *, uint64_t, uint64_t, uint64_t))sal_fn(1))(self, start, end, guard); sal_track(self, start, end, guard, 0);
}
HLE_FORCE("_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmEC2EmmmPKNS1_36AddressSpaceAllocatorForbiddenRegionEm", "the SDK's, then noted when it is the stack region's (AllocateSpace below)", void, h_sal_ctor_base,
          void *self, uint64_t start, uint64_t end, uint64_t guard, const void *forbidden, size_t nforbidden) {
    ((void (*)(void *, uint64_t, uint64_t, uint64_t, const void *, size_t))sal_fn(2))(self, start, end, guard, forbidden, nforbidden); sal_track(self, start, end, guard, nforbidden);
}
HLE_FORCE("_ZN2nn2os6detail21AddressSpaceAllocator13AllocateSpaceEmm", "the SDK's random tries, then the first free gap of the stack region", uint64_t, h_sal_alloc2, void *self, uint64_t size, uint64_t align) {
    uint64_t a = ((uint64_t (*)(void *, uint64_t, uint64_t))sal_fn(3))(self, size, align);
    return a ? a : sal_place(self, size, align, 0);
}
HLE_FORCE("_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmE13AllocateSpaceEmmm", "the SDK's random tries, then the first free gap of the stack region", uint64_t, h_sal_alloc3, void *self, uint64_t size, uint64_t align, uint64_t off) {
    uint64_t a = ((uint64_t (*)(void *, uint64_t, uint64_t, uint64_t))sal_fn(4))(self, size, align, off);
    return a ? a : sal_place(self, size, align, off);
}
HLE_FORCE("_ZN2nn2os6detail25AddressSpaceAllocatorBaseImmE13AllocateSpaceEmmmPFmmE", "the SDK's random tries, then the first free gap of the stack region", uint64_t, h_sal_alloc4, void *self, uint64_t size, uint64_t align, uint64_t off, uint64_t (*random)(uint64_t)) {
    uint64_t a = ((uint64_t (*)(void *, uint64_t, uint64_t, uint64_t, uint64_t (*)(uint64_t)))sal_fn(5))(self, size, align, off, random);
    return a ? a : sal_place(self, size, align, off);
}
