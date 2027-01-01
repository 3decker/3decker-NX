// 3DECKER-NX: which pending GPU writes into guest memory the overlay must look at (DM_VK_GW_TOP, vka_tex.c GWIX_TOP). The overlay (vka_tex_gw_overlay) takes the newest write over each
// byte, so a write that one newer write covers whole need not be in its index: Ori and the Will of the Wisps rewrites the same few KiB of constants all through a frame, and
// each of its 2,660 overlays a frame walked some 1,300 of them. From Ganupi-Peanut 7c0fa219 (Toakhorizone), GPL-3.0-or-later. Different here: a write may also be done with its part
// of a submission (vka_parteff_landed), before the fences of older ones are, so a walk that meets such a write starts again over every write; and so does one after a
// store log came in between writes without a fence (vkgt_mixed). The answers are those of the walk over every write. Plain C: dm/host/tests/t_android_spanix.c
#ifndef VKA_GWTOP_H
#define VKA_GWTOP_H
#include <stdint.h>
// Whether the newer write [lo, hi) covers the older one [xlo, xhi) for as long as both are kept: all its bytes, and never done by its fence before the older one is. fence 0: not
// committed yet, so in recording order. A store log's entry comes in with its fence, maybe a done one, over older writes that are not done: those still show
static inline int vkgt_hides(uint64_t lo, uint64_t hi, uint64_t fence, uint64_t xlo, uint64_t xhi, uint64_t xfence) {
    return xlo >= lo && xhi <= hi && (!fence || (xfence && xfence <= fence));
}
// Whether a list stops being in fence order with this write behind that one: a commit gives its fence to the writes from the end back to the first that has one, so the one before would
// stay without. prev, fence: 0 = none yet
static inline int vkgt_mixed(int any_before, uint64_t prev, uint64_t fence) { return any_before && !prev && fence; }
#endif
