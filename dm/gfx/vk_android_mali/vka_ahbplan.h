// 3DECKER-NX: DM_VK_AHB_ALIAS, the copy mode's memory pools as AHardwareBuffers mapped at the guest's own address, so CPU and GPU see the same pages and nothing is copied:
// what may be aliased, and the account of what is (the calls are in vka_ahb_alias.h). Apart from the engine for the host test. No Android or Vulkan here
#pragma once
#include <stdint.h>

enum { VKAH_MAX = 512, VKAH_FAILS = 4, VKAH_MIN = 64 << 10 };   // aliases at once (each holds file descriptors); failed ones before no more are tried; the smallest range (a smaller pool is cheap to copy)
enum { VKAH_OK, VKAH_OFF, VKAH_SMALL, VKAH_BIG, VKAH_ALIGN, VKAH_FULL, VKAH_MAPS, VKAH_OVER, VKAH_STOPPED };   // vkah_ask's answers: 0 = alias it, else why it is copied
typedef struct {
    struct { uint64_t lo, hi; } r[VKAH_MAX]; int n, max;   // the ranges aliased now, by address
    int on, fails;
    uint64_t bytes, made, copied, copied_bytes, kept_bytes;   // aliased now; aliased and copied since the start; memory never freed (the GPU was not known to be done with it)
} vkah_t;

// Whether the option means anything on this device: Arm's own driver, in the copy mode, with no other way to share memory. want: DM_VK_AHB_ALIAS
static inline int vkah_applies(int want, int arm_driver, int placed, int fd_alias, int staging) { return want > 0 && arm_driver && staging && !placed && !fd_alias; }
// What the self-check found, for buffers of one kind: words the GPU wrote that the CPU read, words the CPU wrote that the GPU read, of nw a round, the worst round of each;
// remap: a second map at a fixed address and mprotect work; atomics: exclusives and atomics on it work; kernel: process_vm_readv reads it
// (dm_guest_read_mapped uses it: without it textures with pending writes would upload black). 1 = usable
static inline int vkah_sound(int nw, int gpu_to_cpu, int cpu_to_gpu, int remap, int atomics, int kernel) { return nw > 0 && gpu_to_cpu == nw && cpu_to_gpu == nw && remap && atomics && kernel; }
// How many aliases the process's file descriptor limit leaves room for: a quarter of it, four each at most
static inline int vkah_room(uint64_t nofile) { uint64_t k = nofile / 16; return k > VKAH_MAX ? VKAH_MAX : (int)k; }

static inline int vkah_at(const vkah_t *t, uint64_t a) {   // the first range that ends past a
    int l = 0, r = t->n;
    while (l < r) { int m = (l + r) / 2; if (t->r[m].hi <= a) l = m + 1; else r = m; }
    return l;
}
// May [lo, hi) be aliased? maps / maps_max: the process's memory maps and their limit (0 or less: not counted yet); an alias splits up to two more off
static inline int vkah_ask(const vkah_t *t, uint64_t lo, uint64_t hi, uint64_t page, int maps, int maps_max) {
    if (!t->on) return VKAH_OFF;
    if (t->fails >= VKAH_FAILS) return VKAH_STOPPED;
    if (hi <= lo || hi - lo < VKAH_MIN) return VKAH_SMALL;
    if (hi - lo > UINT32_MAX) return VKAH_BIG;   // AHardwareBuffer_Desc.width
    if (!page || ((lo | hi) & (page - 1))) return VKAH_ALIGN;
    if (t->n >= t->max || t->n >= VKAH_MAX) return VKAH_FULL;
    if (maps > 0 && maps_max > 0 && (int64_t)maps * 100 >= (int64_t)maps_max * 60) return VKAH_MAPS;
    int i = vkah_at(t, lo);
    return i < t->n && t->r[i].lo < hi ? VKAH_OVER : VKAH_OK;
}
static inline void vkah_add(vkah_t *t, uint64_t lo, uint64_t hi) {   // after vkah_ask said VKAH_OK
    int i = vkah_at(t, lo);
    for (int k = t->n; k > i; k--) t->r[k] = t->r[k - 1];
    t->r[i].lo = lo; t->r[i].hi = hi; t->n++; t->bytes += hi - lo; t->made++;
}
// The alias [lo, hi) has left the guest's address. 1 = free its memory; 0 = keep it for good, as the GPU may still use it (counted), or it was no alias
static inline int vkah_end(vkah_t *t, uint64_t lo, uint64_t hi, int gpu_done) {
    int i = vkah_at(t, lo);
    if (i >= t->n || t->r[i].lo != lo || t->r[i].hi != hi) return 0;
    for (int k = i; k + 1 < t->n; k++) t->r[k] = t->r[k + 1];
    t->n--; t->bytes -= hi - lo;
    if (!gpu_done) t->kept_bytes += hi - lo;
    return gpu_done != 0;
}
static inline const char *vkah_why(int a) {
    static const char *const w[] = {"aliased", "off", "small", "larger than a buffer can be", "not on whole pages", "the most buffers at once", "too many memory maps", "over another alias", "given up after failures"};
    return a >= 0 && a < (int)(sizeof w / sizeof *w) ? w[a] : "?";
}
