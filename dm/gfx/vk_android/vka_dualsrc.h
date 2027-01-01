// 3DECKER-NX: a pixel shader's second blend source made while the game runs, for both engines (from this project's Switch 2 engine: s2/dm/gfx/vk_android vka_shader.c
// fs_module, vka_spvpatch.c). NVN's SRC1 blend factors read colour output 1 as target 0's second source; Vulkan reads one only at Location 0, Index 1. A shader library has such
// a module (DMSH_VK_MOD_DUAL) only for the shaders its profile lists in dual_want.tsv, and a profile without shader tables lists none: the second source then read as zero
// and what the game blended with it was missing, too bright or a plain box (Plants vs. Zombies: Battle for Neighborville, EA SPORTS FC 25). Built alone by
// dm/tools/tests/test_vka_dualsrc.py
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// Whether a library's pixel shader can be given one: it writes exactly float colours 0 and 1 (fout_types: two bits a target, 0 = float)
static inline int vka_dual_shape(uint32_t fout_mask, uint32_t fout_types, uint32_t uint_mask) { return fout_mask == 3 && !(fout_types & 15) && !uint_mask; }

// *w (malloc'd, *nw words) with its output at Location 1 moved to Location 0, Index 1 (one OpDecorate more). 0: no such output (a module already made so among them) or not
// SPIR-V, nothing changed
static inline int vka_spv_dual_source(uint32_t **w, size_t *nw) {
    enum { OpVariable_ = 59, OpDecorate_ = 71, DecLocation_ = 30, DecIndex_ = 32, SCOutput_ = 3, OpFunction_ = 54 };
    const uint32_t *in = *w; size_t n = *nw; if (n < 5 || in[0] != 0x07230203) return 0;
    for (size_t v = 5; v < n && in[v] >> 16 && (in[v] & 0xffff) != OpFunction_; v += in[v] >> 16) {
        if ((in[v] & 0xffff) != OpVariable_ || in[v] >> 16 < 4 || v + 4 > n || in[v + 3] != SCOutput_) continue;
        for (size_t i = 5; i < v && in[i] >> 16; i += in[i] >> 16) {
            if (in[i] != (4u << 16 | OpDecorate_) || in[i + 1] != in[v + 2] || in[i + 2] != DecLocation_ || in[i + 3] != 1) continue;
            uint32_t *o = malloc((n + 4) * 4); if (!o) return 0;
            const uint32_t x[4] = {4u << 16 | OpDecorate_, in[v + 2], DecIndex_, 1};
            memcpy(o, in, (i + 4) * 4); o[i + 3] = 0; memcpy(o + i + 4, x, sizeof x); memcpy(o + i + 8, in + i + 4, (n - i - 4) * 4);
            free(*w); *w = o; *nw = n + 4; return 1;
        }
    }
    return 0;
}
