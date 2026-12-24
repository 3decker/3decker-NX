#pragma once
#include <stdint.h>

// The fence a resource retired now waits for (from BananaNative bfb00da009 (MIT)): the submission being recorded, reserved before it (vka_worker.c), or the next fence when it is
// reserved at its commit (DM_VK_WORKER=0). The last reserved fence alone can already be done while the commands being recorded still read the resource.
static inline uint64_t vka_retire_at(uint64_t reserved, uint64_t (*last)(void)) {
    return reserved ? reserved : last() + 1;
}
