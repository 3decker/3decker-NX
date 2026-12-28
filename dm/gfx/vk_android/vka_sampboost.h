// 3DECKER-NX: the player's finer textures over the game's own samplers (DM_VK_ANISO, DM_VK_LOD_BIAS), pure C (dm/host/tests/t_android_sampboost.c checks it). Both unset: nothing changes.
#pragma once
#include "../nvn/nvn_obj.h"

typedef struct { float aniso, bias; } vksb;   // aniso 0: the game's own; bias 0: as it is

static inline vksb vksb_of(double aniso, double bias) {
    vksb b = {aniso >= 2 ? (float)(aniso > 16 ? 16 : aniso) : 0, (float)(bias < -2 ? -2 : bias < 0 ? bias : 0)};   // (NaN: 0)
    return b;
}
// Colour textures with smooth filtering across their mip levels only: a nearest or mip-nearest sampler, a depth comparison and a min/max reduction read data that must not be blended
// (applying it to every sampler with mip levels is known to break shadows and effects in several games)
static inline int vksb_fits(const samp_par *p) {
    return p->minf == NVN_MIN_FILTER_LINEAR_MIPMAP_LINEAR && p->magf == NVN_MAG_FILTER_LINEAR && p->cmp_mode != NVN_COMPARE_MODE_COMPARE_R_TO_TEXTURE && !p->reduction;
}
// The sampler to make in place of the game's *p. A sampler held to one level (a blur pass, a cube map read by roughness) keeps its level and gets no anisotropy
static inline samp_par vksb_apply(const samp_par *p, vksb b) {
    samp_par q = *p;
    if (!vksb_fits(p) || !(p->lod_max > p->lod_min)) return q;
    if (b.aniso > q.aniso) q.aniso = b.aniso;
    q.lod_bias += b.bias;
    return q;
}
