// 8-bit UNORM rounding of a halfway constant, as the Switch does it (vka_shader.c prep_words; tests: dm/tools/tests/test_unorm_tie.py).
// From Peanuts Native pull request #1679 (aaron4567891-prog, GPL-3.0-or-later). Converting a colour output to 8-bit UNORM, the Switch's GPU rounds a value exactly halfway between two
// codes to the even one; Adreno rounds it up. Sonic Frontiers' G-buffer shaders write a flags byte as the constant 66.5 / 255: 66 on the Switch, 67 on Adreno, whose bit 0 tells the
// lighting pass to skip the sky's fill light, so everything out of the sun was black. A float constant of exactly (n + 0.5) / 255 with n even that only stores into a pixel shader's
// outputs use becomes n / 255, which every rounding writes as n (n odd: both already write n + 1). On a float target the value moves by 0.5 / 255, so only for a profile that asks.
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
// w: the module's words, changed in place. raw_locs: output Locations the caller retypes for integer targets next; their bits reach the target as they are, so they stay. Returns how
// many constants changed
static inline int vka_unorm_tie(uint32_t *w, size_t nw, uint32_t raw_locs) {
    enum { OpEntryPoint = 15, OpTypeFloat = 22, OpConstant = 43, OpVariable = 59, OpStore = 62, OpAccessChain = 65, OpInBoundsAccessChain = 66, OpDecorate = 71, Location = 30, Fragment = 4, Output = 3 };
    enum { FLOAT32 = 1, OUT = 2, CONST = 4, RAW = 8 };
    if (nw < 5) return 0;
    uint32_t bound = w[3]; if (!bound || bound > (1u << 22)) return 0;
    uint8_t *k = calloc(bound, 1); uint32_t *refs = calloc(bound, sizeof *refs), *outst = calloc(bound, sizeof *outst), *at = calloc(bound, sizeof *at);
    int frag = 0, n = 0;
    if (!k || !refs || !outst || !at) goto done;
    for (size_t i = 5; raw_locs && i < nw;) {   // decorations come before the variables
        unsigned len = w[i] >> 16, op = w[i] & 0xffff;
        if (!len || len > nw - i) goto done;
        if (op == OpDecorate && len >= 4 && w[i + 2] == Location && w[i + 1] < bound && w[i + 3] < 32 && (raw_locs >> w[i + 3] & 1)) k[w[i + 1]] |= RAW;
        i += len;
    }
    for (size_t i = 5; i < nw;) {
        unsigned len = w[i] >> 16, op = w[i] & 0xffff;
        if (!len || len > nw - i) goto done;
        if (op == OpEntryPoint && len >= 3 && w[i + 1] == Fragment) frag = 1;
        else if (op == OpTypeFloat && len == 3 && w[i + 2] == 32 && w[i + 1] < bound) k[w[i + 1]] |= FLOAT32;
        else if (op == OpConstant && len == 4 && w[i + 1] < bound && w[i + 2] < bound && (k[w[i + 1]] & FLOAT32)) { k[w[i + 2]] |= CONST; at[w[i + 2]] = (uint32_t)(i + 3); }
        else if (op == OpVariable && len >= 4 && w[i + 3] == Output && w[i + 2] < bound && !(k[w[i + 2]] & RAW)) k[w[i + 2]] |= OUT;
        else if ((op == OpAccessChain || op == OpInBoundsAccessChain) && len >= 4 && w[i + 2] < bound && w[i + 3] < bound && (k[w[i + 3]] & OUT)) k[w[i + 2]] |= OUT;
        else if (op == OpStore && len >= 3 && w[i + 1] < bound && w[i + 2] < bound && (k[w[i + 1]] & OUT)) outst[w[i + 2]]++;
        // every use; a literal equal to the id counts too, which only makes the check stricter
        if (op != OpConstant && op != OpTypeFloat && op != OpEntryPoint) for (unsigned j = 1; j < len; j++) if (w[i + j] < bound && (k[w[i + j]] & CONST)) refs[w[i + j]]++;
        i += len;
    }
    if (!frag) goto done;
    for (uint32_t id = 1; id < bound; id++) {
        if (!(k[id] & CONST) || !outst[id] || refs[id] != outst[id]) continue;
        float f; memcpy(&f, &w[at[id]], 4);
        double v = (double)f * 255.0, fl = floor(v);
        if (!(fl >= 0 && fl <= 254) || fabs(v - fl - 0.5) > 1e-4 || ((long)fl & 1)) continue;
        float g = (float)(fl / 255.0); memcpy(&w[at[id]], &g, 4); n++;
    }
done:
    free(k); free(refs); free(outst); free(at);
    return n;
}
