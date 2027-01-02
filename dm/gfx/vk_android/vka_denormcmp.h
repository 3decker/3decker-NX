// 3DECKER-NX: a compare above zero whose operand is first flushed when it is a denormal, `0.0 < (abs(x) < FLT_MIN ? 0.0 : x)`, written as the equal `x >= FLT_MIN` (DM_VK_DENORM_CMP,
// vka_shader.c denorm_cmp of both engines). That is how the translator writes the console's compare with flushing. QuinaPort found that Mesa's PanVK (Mali-G615) and the Snapdragon drivers
// compile the long form wrongly in the vertex shaders that move DYNASTY WARRIORS 8's characters: a switch read from a uniform came out as zero, and every character stood in its bind pose.
// The result is the same for every value, NaN and infinity included. The words are changed in place, none added. After quinaaa/quinaport-android (vka_shader.c dw8_denorm_cmp_fix, Quina),
// GPL-3.0-or-later (NOTICE). Plain C: dm/tools/tests/test_denorm_cmp.py
#ifndef VKA_DENORMCMP_H
#define VKA_DENORMCMP_H
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { DC_FLOAT = 1, DC_GLSL = 2, DC_FIXED = 4, DC_BUFFER = 8 };   // a 32-bit float type; the GLSL.std.450 import; a pointer type to Uniform, Input or PushConstant memory; a storage buffer's block (Uniform too, and written)
typedef struct { const uint32_t *w; uint32_t bound; uint32_t *at; uint8_t *flag; } dc_ctx;   // at: an id's instruction, 0 for none this reads

static inline uint32_t vka_dc_op(const dc_ctx *c, uint32_t id) { return id < c->bound && c->at[id] ? c->w[c->at[id]] & 0xffff : 0; }
static inline int vka_dc_const(const dc_ctx *c, uint32_t id, uint32_t bits) {
    if (vka_dc_op(c, id) != 43) return 0;
    const uint32_t *k = c->w + c->at[id]; return k[1] < c->bound && (c->flag[k[1]] & DC_FLOAT) && k[3] == bits;
}
// Whether id is a variable of memory the shader cannot write. The translator's storage buffers are Uniform as well, their struct decorated BufferBlock: a store between two loads would change the word
static inline int vka_dc_readonly(const dc_ctx *c, uint32_t id) {
    if (vka_dc_op(c, id) != 59) return 0;
    uint32_t t = c->w[c->at[id] + 1]; if (vka_dc_op(c, t) != 32 || !(c->flag[t] & DC_FIXED)) return 0;
    t = c->w[c->at[t] + 3];
    for (int i = 0; i < 4 && (vka_dc_op(c, t) == 28 || vka_dc_op(c, t) == 29); i++) t = c->w[c->at[t] + 2];   // an array of blocks
    return t < c->bound && !(c->flag[t] & DC_BUFFER) && vka_dc_op(c, t) != 28 && vka_dc_op(c, t) != 29;
}
// Whether x and y are one value: one id, or two loads of one word the shader cannot write
static inline int vka_dc_same(const dc_ctx *c, uint32_t x, uint32_t y) {
    if (x == y) return 1;
    if (vka_dc_op(c, x) != 61 || vka_dc_op(c, y) != 61) return 0;
    uint32_t p = c->w[c->at[x] + 3], q = c->w[c->at[y] + 3];
    if ((vka_dc_op(c, p) != 65 && vka_dc_op(c, p) != 66) || (vka_dc_op(c, q) != 65 && vka_dc_op(c, q) != 66)) return 0;
    const uint32_t *a = c->w + c->at[p], *b = c->w + c->at[q]; uint32_t n = a[0] >> 16;
    return a[1] < c->bound && (c->flag[a[1]] & DC_FIXED) && a[1] == b[1] && n == b[0] >> 16 && !memcmp(a + 3, b + 3, (n - 3) * sizeof *a) && vka_dc_readonly(c, a[3]);
}
// → how many compares were rewritten; 0 leaves the module as it was (also a malformed one, or no memory)
static inline int vka_spv_denorm_cmp(uint32_t *w, size_t nw) {
    if (nw < 5 || nw > UINT32_MAX || w[0] != 0x07230203 || !w[3] || w[3] > 0x3fffff) return 0;
    uint32_t b = w[3]; int found = 0; dc_ctx c = {w, b, calloc(b, sizeof *c.at), calloc(b, 1)};
    if (!c.at || !c.flag) goto end;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t n = w[i] >> 16, op = w[i] & 0xffff; if (!n || n > nw - i) goto end;
        if (op == 11 && n == 6 && w[i + 1] < b && !memcmp(w + i + 2, "GLSL.std.450\0\0\0", 16)) c.flag[w[i + 1]] |= DC_GLSL;
        else if (op == 22 && n == 3 && w[i + 1] < b && w[i + 2] == 32) c.flag[w[i + 1]] |= DC_FLOAT;
        else if (op == 71 && n == 3 && w[i + 1] < b && w[i + 2] == 3) c.flag[w[i + 1]] |= DC_BUFFER;   // BufferBlock
        else if (((op == 32 && n == 4) || (op == 28 && n == 4) || (op == 29 && n == 3)) && w[i + 1] < b) {
            c.at[w[i + 1]] = (uint32_t)i; if (op == 32 && (w[i + 2] == 1 || w[i + 2] == 2 || w[i + 2] == 9)) c.flag[w[i + 1]] |= DC_FIXED;
        }
        else if (((op == 43 && n == 4) || (op == 12 && n == 6) || ((op == 61 || op == 59) && n >= 4) || ((op == 65 || op == 66) && n >= 4) || (op == 169 && n == 6) || (op == 184 && n == 5)) && w[i + 2] < b) c.at[w[i + 2]] = (uint32_t)i;
    }
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        if (w[i] != (5u << 16 | 184) || !vka_dc_const(&c, w[i + 3], 0)) continue;                          // 0.0 < s
        if (vka_dc_op(&c, w[i + 4]) != 169) continue;
        const uint32_t *s = w + c.at[w[i + 4]]; if (!vka_dc_const(&c, s[4], 0) || vka_dc_op(&c, s[3]) != 184) continue;   // s = l ? 0.0 : y
        const uint32_t *l = w + c.at[s[3]]; if (!vka_dc_const(&c, l[4], 0x00800000) || vka_dc_op(&c, l[3]) != 12) continue;   // l = a < FLT_MIN
        const uint32_t *a = w + c.at[l[3]]; if (a[3] >= b || !(c.flag[a[3]] & DC_GLSL) || a[4] != 4 || !vka_dc_same(&c, a[5], s[5])) continue;   // a = abs(x), x the same value as y
        uint32_t y = s[5], least = l[4]; w[i] = 5u << 16 | 190; w[i + 3] = y; w[i + 4] = least; found++;   // y >= FLT_MIN
    }
end:
    free(c.at); free(c.flag);
    return found;
}
#endif
