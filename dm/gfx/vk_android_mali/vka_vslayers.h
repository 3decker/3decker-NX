// 3DECKER-NX: a layered pass of more layers than the driver lets a vertex shader reach (DM_VK_VS_LAYERS). Arm's Mali driver (measured on a Mali-G715, 0xd803000) drops every
// primitive whose layer comes from a vertex shader and is 8 or more, whatever the framebuffer's layer count, and negative ones too; a geometry shader's layer reaches all. Pokemon
// Legends: Z-A draws its 32x32x32 colour-grading table with one instance per slice that way, so slices 8 to 31 stay empty and the world comes out nearly black. The draw is made as it is
// and then again for each later group of layers, over views that start at the group's first layer (vka_draw.c draw_layers), so the vertex shader writes its layer less that base and a
// pixel shader that reads the layer adds the base back: this rewrite. The base is an int at byte 0 of a push constant block.
// After droidplay-core a72a85c5 (enjoyerofslop, dm/android/spv_layer.h), MIT, Copyright (c) 2026 seedds (NOTICE). Plain C: dm/tools/tests/test_vs_layers.py
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
enum { VSL_Vertex = 0, VSL_Fragment = 4, VSL_Layer = 9, VSL_PushConstant = 9 };
// The layer variable of a vertex module that stores it or a pixel module that loads it, and how many times (*acc); 0: neither, or a form the rewrite does not take (a member of a
// block, a push constant block already there, more than one stage, a layer that is not a 32-bit integer)
static uint32_t vsl_scan(const uint32_t *w, size_t n, int *model, uint32_t *ty, uint32_t *acc) {
    uint32_t lv = 0, pt = 0; int i32 = 0; *model = -1; *ty = 0; *acc = 0;
    if (n < 5) return 0;
    for (size_t i = 5; i < n;) {
        uint32_t len = w[i] >> 16, op = w[i] & 0xffff; if (!len || i + len > n) return 0;
        if (op == 15 && len >= 3) { if (*model >= 0) return 0; *model = (int)w[i + 1]; }   // OpEntryPoint
        if (op == 71 && len == 4 && w[i + 2] == 11 && w[i + 3] == VSL_Layer) lv = w[i + 1];   // OpDecorate BuiltIn Layer
        if (op == 72 && len >= 5 && w[i + 3] == 11 && w[i + 4] == VSL_Layer) return 0;
        if (op == 59 && len >= 4) { if (w[i + 3] == VSL_PushConstant) return 0; if (w[i + 2] == lv) pt = w[i + 1]; }   // OpVariable
        if (*model == VSL_Vertex && op == 62 && len >= 3 && w[i + 1] == lv) ++*acc;   // OpStore
        if (*model == VSL_Fragment && op == 61 && len >= 4 && w[i + 3] == lv) ++*acc;   // OpLoad
        i += len;
    }
    if (!lv || !pt || !*acc || (*model != VSL_Vertex && *model != VSL_Fragment)) return 0;
    for (size_t i = 5; i < n; i += w[i] >> 16) if ((w[i] & 0xffff) == 32 && w[i] >> 16 == 4 && w[i + 1] == pt) *ty = w[i + 3];   // OpTypePointer
    for (size_t i = 5; i < n; i += w[i] >> 16) if ((w[i] & 0xffff) == 21 && w[i] >> 16 == 4 && w[i + 1] == *ty && w[i + 2] == 32) i32 = 1;   // OpTypeInt
    return i32 ? lv : 0;
}
// 1: the module takes the base (its pipelines' layouts need the push constant)
static inline int vka_spv_layer_reads_base(const uint32_t *w, size_t n) { int m; uint32_t t, a; return vsl_scan(w, n, &m, &t, &a) != 0; }
// The module with its layer less the base (vertex) or plus it (pixel), malloc'd, *on words; NULL: nothing to do
static inline uint32_t *vka_spv_layer_base(const uint32_t *w, size_t n, size_t *on) {
    int model; uint32_t it, acc, lv = vsl_scan(w, n, &model, &it, &acc); if (!lv) return NULL;
    uint32_t *o = malloc((n + 28 + 14 * (size_t)acc) * 4); if (!o) return NULL;
    uint32_t id = w[3], st = id++, pst = id++, pv = id++, pi = id++, c0 = id++; size_t k = 5; int types = 0; memcpy(o, w, 20);
#define VSL(...) do { const uint32_t t_[] = {__VA_ARGS__}; memcpy(o + k, t_, sizeof t_); o[k] |= (uint32_t)(sizeof t_ / 4) << 16; k += sizeof t_ / 4; } while (0)
    for (size_t i = 5; i < n;) {
        uint32_t len = w[i] >> 16, op = w[i] & 0xffff;
        if (op == 54 && !types++) {   // before the first function: struct { int base; }, its pointer and variable, the member's pointer and index
            VSL(30, st, it); VSL(32, pst, VSL_PushConstant, st); VSL(59, pst, pv, VSL_PushConstant); VSL(32, pi, VSL_PushConstant, it); VSL(43, it, c0, 0);
        }
        int store = model == VSL_Vertex && op == 62 && w[i + 1] == lv, load = model == VSL_Fragment && op == 61 && w[i + 3] == lv;
        uint32_t ac = id, b = id + 1, v = id + 2; if (store || load) id += 3;
        if (store) { VSL(65, pi, ac, pv, c0); VSL(61, it, b, ac); VSL(130, it, v, w[i + 2], b); }   // value - base
        memcpy(o + k, w + i, len * 4);
        if (store) o[k + 2] = v;
        if (load) o[k + 2] = v;
        if (op == 15 && w[1] >= 0x10400) { o[k] += 1u << 16; o[k + len] = pv; k++; }   // SPIR-V 1.4 lists every global of the entry point
        k += len;
        if (load) { VSL(65, pi, ac, pv, c0); VSL(61, it, b, ac); VSL(128, w[i + 1], w[i + 2], v, b); }   // what was loaded + base, under the old name
        if (op == 71 && w[i + 1] == lv && len == 4 && w[i + 2] == 11) { VSL(71, st, 2); VSL(72, st, 0, 35, 0); }   // Block, Offset 0
        i += len;
    }
#undef VSL
    o[3] = id; *on = k; return o;
}
