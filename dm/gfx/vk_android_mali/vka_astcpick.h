// 3DECKER-NX: decisions of DM_VK_MALI_TEX_OUTPUT=1 (BC textures kept as ASTC 4x4), without Vulkan, for dm/host/tests/t_android_mali_astcpick.c
#ifndef VKA_ASTCPICK_H
#define VKA_ASTCPICK_H
#include <stdint.h>
// Whether a texture's flags (NVN_TEXTURE_FLAGS_*) let it be kept as ASTC. pool: 0 not known, 1 an ordinary pool, 2 a virtual (sparse) one.
// Unreal Engine 4 puts SPARSE (0x20) on every texture it streams, in ordinary pools too: refused for the flag alone, no texture of Demon Slayer or Stray was ever packed.
// Only a virtual pool needs the unpacked image (upload_sparse_parts writes it in bands of RGBA8 rows), and a texture with no known pool could be in one
static inline int vka_astc_flags_ok(uint32_t flags, int pool) {
    if (flags & (1u | 4u | 8u | 0x10u | 0x40u)) return 0;   // DISPLAY, IMAGE, COMPRESSIBLE, LINEAR, LINEAR_RENDER_TARGET
    return pool != 2 && (!(flags & 0x20u) || pool == 1);
}
// One axis of a copy between two images of 4-texel blocks: offsets on a block, and the length, cut to both levels, whole blocks or up to the edge of both (Vulkan's rule for
// block-compressed images). The mips of 2 and 1 texels end at the edge: refused for their length, every streamed texture would be unpacked at its first mip move
static inline int vka_astc_copy_axis_ok(int32_t so, int32_t dof, int32_t len, uint32_t sl, uint32_t dl) {
    if (so < 0 || dof < 0 || len <= 0 || (so & 3) || (dof & 3)) return 0;
    int64_t n = len;
    if (n > (int64_t)sl - so) n = (int64_t)sl - so;
    if (n > (int64_t)dl - dof) n = (int64_t)dl - dof;
    return n > 0 && (!(n & 3) || (so + n == (int64_t)sl && dof + n == (int64_t)dl));
}
// The texels a region of whole blocks covers, cut to its level's edge (0: none)
static inline uint32_t vka_astc_extent(uint32_t o, uint32_t n, uint32_t level) { return o >= level ? 0 : n > level - o ? level - o : n; }
#endif
