// 3DECKER-NX: uniform buffer reads that pick a vector's component at an index the shader computes, made a load of the whole vector and OpVectorExtractDynamic (DM_VK_UBO_COMPONENT,
// vka_shader.c ubo_comp). Maxwell reads a constant buffer at a register offset per thread, which the translator writes as data[offset >> 4][(offset >> 2) & 3]. Turnip on an Adreno 740
// does not give every pixel its own component when that index differs inside a draw: cut up letters, white steps along hair. The value read is the same on every driver.
// After nx2android 5d008963 (gfx_vk_ubo_comp.c, rospec14; #850, ElHereward), its nxnative folder, MIT, Copyright (c) 2026 seedds (NOTICE). Plain C: dm/tools/tests/test_ubo_component.py
#ifndef VKA_UBOCOMP_H
#define VKA_UBOCOMP_H
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { UC_BLOCK = 1, UC_UBO = 2, UC_CONST = 4, UC_VEC = 8, UC_ARR = 16, UC_STRUCT = 32 };
typedef struct { const uint32_t *w; size_t nw; uint32_t bound; uint8_t *flag; uint32_t *a, *to, *uses, *uni; } uc_ctx;
// a: an array's element type, a constant's value, a variable's pointer type; to: a pointer's pointee, a struct's first word; uses: 1 for a load, 2 and more for anything else;
// uni: the first Uniform pointer type to a type (UINT32_MAX: to be made)

// The vector type whose component the access chain at w[i] (n words) picks with its last index, when that index is no constant and the chain is loaded once, right after; else 0
static inline uint32_t vka_uc_site(const uc_ctx *c, size_t i) {
    const uint32_t *w = c->w; uint32_t n = w[i] >> 16, op = w[i] & 0xffff, b = c->bound;
    if ((op != 65 && op != 66) || n < 5 || n > 24 || i + n >= c->nw || w[i + 2] >= b || w[i + 3] >= b) return 0;
    const uint32_t *l = w + i + n; uint32_t ln = *l >> 16;
    if ((*l & 0xffff) != 61 || ln < 4 || ln > 7 || l[3] != w[i + 2] || c->uses[w[i + 2]] != 1 || !(c->flag[w[i + 3]] & UC_UBO)) return 0;
    if (w[i + n - 1] >= b || (c->flag[w[i + n - 1]] & UC_CONST)) return 0;
    uint32_t t = c->to[c->a[w[i + 3]]];
    for (uint32_t k = 4; k < n - 1; k++) {
        uint32_t x = w[i + k];
        if (!t || t >= b || x >= b) return 0;
        if (c->flag[t] & UC_ARR) t = c->a[t];
        else if ((c->flag[t] & UC_STRUCT) && (c->flag[x] & UC_CONST)) { uint32_t s = c->to[t], m = c->a[x], have = (w[s] >> 16) - 2; if (m >= have) return 0; t = w[s + 2 + m]; }
        else return 0;
    }
    return t && t < b && (c->flag[t] & UC_VEC) ? t : 0;
}
// A copy of the module with every such read rewritten (*sites: how many), to free; NULL when there is none, the module is malformed or memory ran out
static inline uint32_t *vka_spv_ubo_component(const uint32_t *w, size_t nw, size_t *out_nw, int *sites) {
    *sites = 0;
    if (nw < 5 || w[0] != 0x07230203 || !w[3] || w[3] > 0x3fffff) return NULL;
    uint32_t b = w[3], *o = NULL, *mem = calloc(b, 4 * sizeof *mem), nb = b; uint8_t *flag = calloc(b, 1); size_t fn = 0, n_out = 0, types = 0; int found = 0;
    if (!mem || !flag) goto end;
    uc_ctx c = {w, nw, b, flag, mem, mem + b, mem + 2 * (size_t)b, mem + 3 * (size_t)b};
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t n = w[i] >> 16, op = w[i] & 0xffff; if (!n || n > nw - i) goto end;
        uint32_t x = n > 1 ? w[i + 1] : b, y = n > 2 ? w[i + 2] : b;
        if (op == 54 && !fn) fn = i;
        if (!fn && x < b) {
            if (op == 71 && n == 3 && y == 2) flag[x] |= UC_BLOCK;   // OpDecorate Block
            else if (op == 23 && n == 4) flag[x] |= UC_VEC;
            else if ((op == 28 || op == 29) && n >= 3) { flag[x] |= UC_ARR; c.a[x] = y; }
            else if (op == 30 && i < UINT32_MAX) { flag[x] |= UC_STRUCT; c.to[x] = (uint32_t)i; }
            else if (op == 32 && n == 4 && y == 2 && w[i + 3] < b) { c.to[x] = w[i + 3]; if (!c.uni[w[i + 3]]) c.uni[w[i + 3]] = x; }   // OpTypePointer Uniform
            else if (op == 59 && n >= 4 && w[i + 3] == 2 && y < b) { c.a[y] = x; if (c.to[x] < b && (flag[c.to[x]] & UC_BLOCK) && (flag[c.to[x]] & UC_STRUCT)) flag[y] |= UC_UBO; }
            else if (((op >= 41 && op <= 46) || (op >= 48 && op <= 52)) && n >= 3 && y < b) { flag[y] |= UC_CONST; c.a[y] = op == 43 && n == 4 ? w[i + 3] : UINT32_MAX; }
        }
        if (!fn) continue;   // a chain is used inside its function alone
        if (op == 61 && n >= 4) { if (w[i + 3] < b) c.uses[w[i + 3]]++; }
        else for (uint32_t k = op == 65 || op == 66 ? 3 : 1; k < n; k++) if (w[i + k] < b) c.uses[w[i + k]] += 2;   // a literal there too: only ever fewer rewrites
    }
    if (!fn) goto end;
    for (size_t i = fn; i < nw; i += w[i] >> 16) { uint32_t v = vka_uc_site(&c, i); if (v) { found++; if (!c.uni[v]) { c.uni[v] = UINT32_MAX; types++; } } }
    if (!found || !(o = malloc((nw + types * 4 + (size_t)found * 4) * 4))) goto end;
    memcpy(o, w, fn * 4); n_out = fn;
    for (uint32_t t = 1; types && t < b; t++) if (c.uni[t] == UINT32_MAX) { o[n_out++] = 4u << 16 | 32; o[n_out++] = c.uni[t] = nb++; o[n_out++] = 2; o[n_out++] = t; }
    for (size_t i = fn; i < nw;) {
        uint32_t n = w[i] >> 16, v = vka_uc_site(&c, i);
        if (!v) { memcpy(o + n_out, w + i, n * (size_t)4); n_out += n; i += n; continue; }
        const uint32_t *l = w + i + n; uint32_t ln = *l >> 16, pv = nb++, vv = nb++;   // %pv = the chain without its last index; %vv = OpLoad %vector %pv; %r = the component of %vv
        memcpy(o + n_out, w + i, (n - 1) * (size_t)4); o[n_out] = (n - 1) << 16 | (w[i] & 0xffff); o[n_out + 1] = c.uni[v]; o[n_out + 2] = pv; n_out += n - 1;
        memcpy(o + n_out, l, ln * (size_t)4); o[n_out + 1] = v; o[n_out + 2] = vv; o[n_out + 3] = pv; n_out += ln;
        o[n_out++] = 5u << 16 | 77; o[n_out++] = l[1]; o[n_out++] = l[2]; o[n_out++] = vv; o[n_out++] = w[i + n - 1];
        i += n + ln;
    }
    o[3] = nb; *out_nw = n_out; *sites = found;
end:
    free(mem); free(flag); return o;
}
#endif
