// 3DECKER-NX: a pass of 1x colour targets with a multisampled depth target (DM_VK_MIXED_DEPTH, a game's option; after Polar's msrt_upgrade, MIT): what vka_draw.c msrt_upgrade decides,
// without Vulkan (dm/tools/tests/test_vk_mixed_depth.py). The Switch draws such a pass; core Vulkan needs one sample count, so the colour goes to a shadow with the depth's samples and
// is resolved into the 1x target at the pass's end. The shadow must begin with what the target holds: a clear of all of it, or the shadow's own last pass when nothing has
// written the target since (a pass ended half way by a copy or an update and opened again)
#ifndef VKA_MIXDEPTH_H
#define VKA_MIXDEPTH_H
#include <stdint.h>
typedef struct { uint32_t w, h, nl; } vkmd_ext;
static inline int vkmd_ext_same(vkmd_ext a, vkmd_ext b) { return a.w == b.w && a.h == b.h && a.nl == b.nl; }
// Whether a colour target can have a shadow: a 1x float or normalized 2D target of the depth level's size and layers
static inline int vkmd_target_ok(int kind, uint32_t samples, int is3d, vkmd_ext c, vkmd_ext d) { return !kind && samples == 1 && !is3d && c.nl && vkmd_ext_same(c, d); }
static inline int vkmd_clear_covers(int32_t x, int32_t y, uint32_t w, uint32_t h, uint32_t nl, vkmd_ext d) { return !x && !y && w == d.w && h == d.h && nl == d.nl; }
// Whose content a shadow's image holds since its last resolve. gen: the target's write count (vka_img.wgen) after that resolve; opening a pass over the target counts one more
typedef struct { const void *im; uint64_t img; uint32_t lv, l0; uint16_t gen; } vkmd_own;
static inline int vkmd_holds(const vkmd_own *o, const void *im, uint32_t lv, uint32_t l0, uint64_t img, uint16_t gen_open) {
    return o->im && o->im == im && o->lv == lv && o->l0 == l0 && o->img == img && (uint16_t)(o->gen + 1) == gen_open;
}
#endif
