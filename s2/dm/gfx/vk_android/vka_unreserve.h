// 3DECKER-NX: give back an address range reserved for a driver's placed map (the start's memory probes), without the part the driver has unmapped itself.
// vkUnmapMemory2 of a placed map leaves a hole there, and from that moment the hole belongs to whoever maps next: any thread's mmap(NULL) may land in it. munmap over the
// whole reservation then takes that thread's memory away. Seen in Mario Kart World's start (2026-12-25): Android's own drawing thread maps its first vertex buffer while the
// readiness check runs, and it wrote to a map that was gone (SIGSEGV in libhwui.so, two seconds after the start; the gap in the map list was the probe's 68 KiB exactly).
// After a placed map was asked for, [at, at + n) is therefore never unmapped here. A driver that refused the map leaves it reserved without access: address space, no memory
#ifndef VKA_UNRESERVE_H
#define VKA_UNRESERVE_H
#include <stddef.h>
#include <stdint.h>
#include <sys/mman.h>
#include <unistd.h>

// base, total: the reservation (mmap's result and length); at, n: where the placed map was asked for and its length; asked: 0 = no placed map was tried, all of it goes
static inline void vka_unreserve(void *base, size_t total, uintptr_t at, size_t n, int asked) {
    uintptr_t pg = (uintptr_t)sysconf(_SC_PAGESIZE), lo = (uintptr_t)base, hi = (lo + total + pg - 1) & ~(pg - 1);
    if (!asked) { munmap(base, total); return; }
    uintptr_t a = at & ~(pg - 1), b = (at + n + pg - 1) & ~(pg - 1);
    if (a > lo) munmap(base, a - lo);
    if (b < hi) munmap((void *)b, hi - b);
}
#endif
