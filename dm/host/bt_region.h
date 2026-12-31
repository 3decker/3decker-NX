// Buffer <-> texture copies (vka_exec.c copy_bt of both Switch 1 Vulkan trees). From BananaNative 7e66696f and c608ec26 (MIT).
#pragma once
#include <stdint.h>

enum { BT_BATCH = 64 };   // regions recorded by one call; a copy of more layers takes more calls

// The texels of a copy's span of n from at which a level of size texels has. A compressed region may be rounded up to whole blocks, past a mip that ends inside its last
// block (4x4 on a 2x2 mip): the blocks are the same, and Vulkan wants the extent to end at the mip's edge. A span over more blocks, or a format without blocks, comes
// back as it is.
static inline uint32_t bt_extent(uint32_t at, uint32_t n, uint32_t size, uint32_t block) {
    uint32_t left = at < size ? size - at : 0;
    return block && n > left && (n - 1) / block < (left + block - 1) / block ? left : n;
}
