// How long one frame may still stand waiting for new graphics pipelines (DM_VK_PSO_FRAME_WAIT_MS, vka_pso.c fw_wait). Plain C, for the unit test (test_vka_frame_wait.py)
// 3DECKER-NX: after Swap2-Native's DM_VK_PSO_FRAME_WAIT_MS (PR 66, MIT)
#pragma once
#include <stdint.h>
typedef struct { uint64_t frame, left; int open; } vkfw;   // left: nanoseconds, of frame; open: the first call has been
static inline uint64_t vkfw_left(vkfw *b, uint64_t frame, int ms) {
    if (!b->open || b->frame != frame) { b->open = 1; b->frame = frame; b->left = ms > 0 ? (uint64_t)ms * 1000000ull : 0; }
    return b->left;
}
static inline void vkfw_spend(vkfw *b, uint64_t ns) { b->left = ns >= b->left ? 0 : b->left - ns; }
// A draw that may be left out when the frame has nothing left: it only adds to targets the game draws again (redrawn: the caller's), changes no memory, and its work ends in those targets
static inline int vkfw_may_skip(uint8_t raster_discard, uint8_t mem_writes, uint8_t mesh) { return !raster_discard && !mem_writes && !mesh; }
