// 3DECKER-NX: the size a uniform buffer is bound with (DM_VK_UB_ROUND, vka_draw.c ub_grow of both engines). Maxwell sizes a constant buffer in 256-byte units (CB_SIZE), so on the
// console a shader reads up to the next 256 bytes past the size the game bound, where Vulkan's robust access reads zeros.
// From igawa6/peanuts-native pull request 2670 (Shape6253), GPL-3.0-or-later. Plain C: dm/host/tests/t_android_ubround.c
#ifndef VKA_UBROUND_H
#define VKA_UBROUND_H
#include <stdint.h>

// size rounded up to 256 bytes, at most the device's range; 0 (not declared) and a size above the range stay (ubo_desc gives those its own)
static inline uint64_t vka_ub_round(uint64_t size, uint64_t range) {
    if (!size || size > range) return size;
    uint64_t r = (size + 255) & ~(uint64_t)255;
    return r > range ? range : r;
}
// The size to bind: the rounded one only where its bytes are there. run: how many of them from the buffer's start are in one piece of GPU memory (0: in none, the CPU's bytes are
// copied; tail: those past the game's size can be read)
static inline uint64_t vka_ub_bound(uint64_t size, uint64_t rounded, uint64_t run, int tail) { return rounded > size && (run ? run >= rounded : tail) ? rounded : size; }
#endif
