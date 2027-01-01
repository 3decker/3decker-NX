// 3DECKER-NX: the console's separate multiply and add kept apart in the shaders that place vertices (DM_VK_VS_PRECISE, vka_shader.c vs_precise of both engines). Maxwell rounds each
// FMUL and FADD on its own and fuses only where the program says FFMA (a GLSL Fma in the module, which stays); a Vulkan driver may join an OpFMul and an OpFAdd as it likes. Two vertex
// shaders that add the same products in another order then give one vertex two depths, and a pass that tests against the other's depth fails in blocks.
// After droidplay-core 22522e03 (enjoyerofslop, dm/android/spv_precise.h), MIT, Copyright (c) 2026 seedds (NOTICE). Plain C: dm/host/tests/t_android_vsprecise.c
#ifndef VKA_VSPRECISE_H
#define VKA_VSPRECISE_H
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// FNegate, FAdd, FSub, FMul, and the vector, matrix and dot products (VectorTimesScalar 142 .. Dot 148, without OuterProduct)
static inline int vka_vp_op(uint32_t op) { return op == 127 || op == 129 || op == 131 || op == 133 || (op >= 142 && op <= 148 && op != 147); }
// The instructions before a module's first type: capabilities to debug names and annotations. The new decorations go at their end
static inline int vka_vp_head(uint32_t op) {
    return (op >= 2 && op <= 8) || op == 10 || op == 11 || (op >= 14 && op <= 17) || op == 330 || op == 331 || (op >= 71 && op <= 75) || op == 332 || op == 5632 || op == 5633;
}
// A copy of the module with NoContraction on every such result that lacks it (*marked: how many), to free; NULL when there is none, the module is malformed or memory ran out
static inline uint32_t *vka_spv_vs_precise(const uint32_t *w, size_t nw, size_t *out_nw, int *marked) {
    *marked = 0;
    if (nw < 5 || w[0] != 0x07230203 || !w[3] || w[3] > 0x3fffff) return NULL;
    uint32_t bound = w[3], *o = NULL; size_t at = 0, count = 0;
    uint8_t *done = calloc(bound, 1); if (!done) return NULL;
    for (size_t i = 5; i < nw;) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16;
        if (!len || len > nw - i) goto end;
        if (!at && !vka_vp_head(op)) at = i;
        if (op == 71 && len == 3 && w[i + 2] == 42 && w[i + 1] < bound) done[w[i + 1]] = 1;   // OpDecorate NoContraction
        if (at && vka_vp_op(op) && len >= 4 && w[i + 2] < bound && !done[w[i + 2]]) count++;
        i += len;
    }
    if (!count || !(o = malloc((nw + 3 * count) * 4))) goto end;
    memcpy(o, w, at * 4);
    size_t q = at;
    for (size_t i = at; i < nw; i += w[i] >> 16)
        if (vka_vp_op(w[i] & 0xffff) && w[i] >> 16 >= 4 && w[i + 2] < bound && !done[w[i + 2]]) { o[q++] = 3u << 16 | 71; o[q++] = w[i + 2]; o[q++] = 42; }
    memcpy(o + q, w + at, (nw - at) * 4);
    *out_nw = nw + 3 * count; *marked = (int)count;
end:
    free(done); return o;
}
#endif
