// 3DECKER-NX: DM_VK_ANISO and DM_VK_LOD_BIAS (vka_sampboost.h): which samplers they change, and that unset they change none
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_sampboost.h"

int main(void) {
    samp_par g; memset(&g, 0, sizeof g);
    g.minf = NVN_MIN_FILTER_LINEAR_MIPMAP_LINEAR; g.magf = NVN_MAG_FILTER_LINEAR; g.aniso = 1; g.lod_max = 9; g.lod_bias = -0.5f;
    vksb none = vksb_of(0, 0), full = vksb_of(8, -1);
    samp_par q = vksb_apply(&g, none); assert(!memcmp(&q, &g, sizeof g));
    q = vksb_apply(&g, full); assert(q.aniso == 8 && q.lod_bias == -1.5f && q.lod_max == 9 && q.minf == g.minf);
    g.aniso = 16; q = vksb_apply(&g, full); assert(q.aniso == 16); g.aniso = 1;   // never less than the game's
    samp_par no[6]; for (int i = 0; i < 6; i++) no[i] = g;
    no[0].minf = NVN_MIN_FILTER_LINEAR_MIPMAP_NEAREST; no[1].magf = NVN_MAG_FILTER_NEAREST; no[2].cmp_mode = NVN_COMPARE_MODE_COMPARE_R_TO_TEXTURE;
    no[3].reduction = NVN_SAMPLER_REDUCTION_MIN; no[4].lod_min = no[4].lod_max = 3; no[5].minf = NVN_MIN_FILTER_LINEAR;
    for (int i = 0; i < 6; i++) { q = vksb_apply(&no[i], full); assert(!memcmp(&q, &no[i], sizeof q)); }
    assert(vksb_of(1, 1).aniso == 0 && vksb_of(1, 1).bias == 0 && vksb_of(99, -99).aniso == 16 && vksb_of(99, -99).bias == -2 && vksb_of(NAN, NAN).aniso == 0 && vksb_of(NAN, NAN).bias == 0);
    puts("OK android_sampboost: colour samplers with linear mip filtering only; unset changes nothing");
}
