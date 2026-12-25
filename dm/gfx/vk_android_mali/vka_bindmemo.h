// 3DECKER-NX: two savings of MaliPeanutGPT's (MIT, Copyright (c) 2026 seedds and Swap2-Native contributors) on what a draw binds, both off by default (vka_draw.c). No Vulkan here
#pragma once
#include <stdint.h>
#include <string.h>
// DM_VK_MALI_DRV_STAMP_GUARD (598423e7): n bytes bound at dst. 1 = the binding's stamp moves: with the guard only when the bytes are others, else always, so what is kept by
// the stamp (vka_draw.c, DM_VK_DRV_MEMO) outlives a bind of what is bound already
static inline int vkbm_put(void *dst, const void *src, size_t n, int guard) {
    if (guard && (!n || !memcmp(dst, src, n))) return 0;
    if (n) memcpy(dst, src, n);
    return 1;
}
// The slot of a buffer binding in the copy mode's table of a submission. The first form takes the product's low bits, which depend only on the address's low bits: addresses
// aligned to 256 bytes with one size all meet in one slot. DM_VK_MALI_SW_HASH_OPT (8f398251) takes its top bits. The table compares the whole binding, so a slot decides only
// whether it is found again
enum { VKBM_SLOTS = 256 };
static inline uint32_t vkbm_slot(uint64_t addr, uint64_t size, uint64_t storage, int hash) {
    if (hash) return (uint32_t)((((addr >> 4) ^ (size << 20) ^ storage) * 0x9e3779b97f4a7c15ull) >> 56);
    return (uint32_t)(((addr * 0x9e3779b97f4a7c15ull) ^ size ^ storage) & (VKBM_SLOTS - 1));
}
