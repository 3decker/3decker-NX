// 3DECKER-NX: DM_VK_CHUNK_COST: a driver that spends milliseconds in every vkQueueSubmit gets a long submission whole, not in parts (vka_exec.c chunk_check). PanVK on a Mali without
// coherent memory writes the CPU's cache out for all the memory the GPU can read before each submit: 33 parts of a frame were 33 times that. Judged by the time measured, not by the
// driver's name. No Vulkan here: dm/host/tests/t_android_mali_subcost.c
#pragma once
#include <stdint.h>
enum { VKSC_LOOK = 16 };   // submits before the first answer, and about how many the mean covers
typedef struct { uint64_t mean_ns; uint32_t n; } vksc_mean;   // one writer at a time (the queue's lock)
// A submit's time in the driver. One sample counts for at most four times lim_ns: one long stall (a compile, the phone's scheduler) decides nothing
static inline void vksc_add(vksc_mean *m, uint64_t ns, uint64_t lim_ns) {
    if (lim_ns && ns > 4 * lim_ns) ns = 4 * lim_ns;
    if (m->n < VKSC_LOOK) m->n++;
    m->mean_ns = m->mean_ns - m->mean_ns / m->n + ns / m->n;
}
// Whole submissions from here? was: the answer so far. Dear over the limit, cheap again only under half of it
static inline int vksc_dear(uint64_t mean_ns, uint32_t n, uint64_t lim_ns, int was) {
    if (!lim_ns || n < VKSC_LOOK) return 0;
    return was ? mean_ns * 2 >= lim_ns : mean_ns > lim_ns;
}
