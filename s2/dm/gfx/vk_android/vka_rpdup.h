// 3DECKER-NX: one colour view bound at two slots of a pass (vka_draw.c rp_begin; DM_VK_RT_DUP), pure logic, free of Vulkan so dm/host/tests/t_android_rpdup.c can check it.
// Breath of the Wild binds the same colour view at slots 1 and 2 (upstream PR #3646, Filip722). A tiled GPU loads both copies and may store the unwritten one last, over what the
// draws put in the other. The slot the draw writes keeps the view, the others stay empty; a later draw that writes an empty one ends the pass and the next pass keeps that slot
#ifndef VKA_RPDUP_H
#define VKA_RPDUP_H
#include <stdint.h>
// The colour slots a draw can write: its pixel shader's outputs (fout) with a component both the channel mask (chmask, 4 bits a slot) and the module (comp) have
static inline uint8_t vkrd_writes(uint32_t fout, uint32_t chmask, const uint8_t comp[8]) {
    uint8_t m = 0;
    for (int i = 0; i < 8; i++) if ((fout >> i & 1) && (chmask >> (4 * i) & 0xf & comp[i])) m |= (uint8_t)(1u << i);
    return m;
}
// views: slots that name the very same colour view; writes: those the draw writes. The slot that keeps it: the written one, or the first when none is. -1: several are
// written (they cannot be one slot without changing the shader's outputs), or no slot: the pass is left as it is
static inline int vkrd_owner(uint8_t views, uint8_t writes) {
    unsigned active = views & writes;
    if (!views || (active & (active - 1))) return -1;
    return __builtin_ctz(active ? active : views);
}
// The slots left empty, for n slots whose views are v[] (0: none); own[i]: the slot that takes i's clears (i itself when it keeps its view)
static inline uint8_t vkrd_plan(const uint64_t *v, int n, uint8_t writes, int8_t own[8]) {
    uint8_t seen = 0, empty = 0;
    for (int i = 0; i < 8; i++) own[i] = (int8_t)i;
    for (int i = 0; i < n && i < 8; i++) {
        if (!v[i] || (seen >> i & 1)) continue;
        uint8_t views = (uint8_t)(1u << i);
        for (int j = i + 1; j < n && j < 8; j++) if (v[j] == v[i]) views |= (uint8_t)(1u << j);
        seen |= views;
        if (views == (uint8_t)(1u << i)) continue;
        int o = vkrd_owner(views, writes);
        if (o < 0) continue;
        for (int j = i; j < n && j < 8; j++) if (j != o && (views >> j & 1)) { own[j] = (int8_t)o; empty |= (uint8_t)(1u << j); }
    }
    return empty;
}
#endif
