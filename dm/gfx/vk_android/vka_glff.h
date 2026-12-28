// 3DECKER-NX: OpenGL 1.x's fixed pipeline over OpenGL ES 3 (DM_GL_FIXED, UnMetal's option; vka_glff.inc has the calls): the matrix stacks, the texture environment, quads as triangles
// and the two shaders, without GL's headers so the PC tests them (dm/tools/tests/test_gl_fixed.py). The matrices, the environment's table and the limits follow nxnative's fixed
// pipeline for the Mac (hle_gl.m "Fixed function" and gl_ff.metal, seedds, MIT). One texture unit; no lighting, fog, texture coordinate generation nor GL_COMBINE
#ifndef VKA_GLFF_H
#define VKA_GLFF_H
#include <math.h>
#include <stdint.h>
#include <string.h>
enum { FF_DEPTH = 32, FF_UNITS = 8, FF_MODELVIEW = 0x1700, FF_PROJECTION, FF_TEXTURE,
       FF_MODULATE = 0x2100, FF_DECAL = 0x2101, FF_BLEND = 0x0be2, FF_REPLACE = 0x1e01, FF_ADD = 0x104 };
typedef struct { float m[FF_DEPTH][16]; int top; } ff_stack;
typedef struct {
    ff_stack mv, pr, tx[FF_UNITS]; uint32_t mode;
    float color[4], psize;
    int cunit;                                 // glClientActiveTexture
    uint32_t arrays;                           // glEnableClientState: 1 vertex, 2 normal, 4 colour, 8 unit 0's coordinates
    uint32_t tex2d;                            // GL_TEXTURE_2D enabled, a bit per unit
    uint32_t env[FF_UNITS]; float envc[FF_UNITS][4];
    int atest; uint32_t afunc; float aref;
} ff_state;
static inline void ff_ident(float *m) { memset(m, 0, 64); m[0] = m[5] = m[10] = m[15] = 1; }
static inline void ff_init(ff_state *f) {
    memset(f, 0, sizeof *f);
    f->mode = FF_MODELVIEW; f->afunc = 0x207 /* ALWAYS */; f->psize = 1;
    for (int k = 0; k < 4; k++) f->color[k] = 1;
    ff_ident(f->mv.m[0]); ff_ident(f->pr.m[0]);
    for (int u = 0; u < FF_UNITS; u++) { ff_ident(f->tx[u].m[0]); f->env[u] = FF_MODULATE; }
}
static inline ff_stack *ff_cur(ff_state *f, int unit) { return f->mode == FF_MODELVIEW ? &f->mv : f->mode == FF_PROJECTION ? &f->pr : &f->tx[unit >= 0 && unit < FF_UNITS ? unit : 0]; }
static inline float *ff_top(ff_stack *s) { return s->m[s->top]; }
static inline void ff_mul(float *o, const float *a, const float *b) {   // o = a x b, by columns; o may be a or b
    float r[16];
    for (int c = 0; c < 4; c++) for (int k = 0; k < 4; k++) r[c * 4 + k] = a[k] * b[c * 4] + a[4 + k] * b[c * 4 + 1] + a[8 + k] * b[c * 4 + 2] + a[12 + k] * b[c * 4 + 3];
    memcpy(o, r, sizeof r);
}
static inline int ff_push(ff_stack *s) { if (s->top + 1 >= FF_DEPTH) return 0; memcpy(s->m[s->top + 1], s->m[s->top], 64); s->top++; return 1; }
static inline int ff_pop(ff_stack *s) { if (!s->top) return 0; s->top--; return 1; }
static inline void ff_rotate(float *m, float deg, float x, float y, float z) {   // counter-clockwise looking down the axis
    float l = sqrtf(x * x + y * y + z * z); if (l == 0) return;
    x /= l; y /= l; z /= l;
    float c = cosf(deg * 3.14159265358979f / 180), s = sinf(deg * 3.14159265358979f / 180), k = 1 - c;
    const float r[16] = {x * x * k + c, y * x * k + z * s, x * z * k - y * s, 0, x * y * k - z * s, y * y * k + c, y * z * k + x * s, 0, x * z * k + y * s, y * z * k - x * s, z * z * k + c, 0, 0, 0, 0, 1};
    ff_mul(m, m, r);
}
static inline void ff_translate(float *m, float x, float y, float z) { float t[16]; ff_ident(t); t[12] = x; t[13] = y; t[14] = z; ff_mul(m, m, t); }
static inline void ff_scale(float *m, float x, float y, float z) { float t[16]; ff_ident(t); t[0] = x; t[5] = y; t[10] = z; ff_mul(m, m, t); }
static inline int ff_ortho(float *m, double l, double r, double b, double t, double n, double f) {   // 0: GL_INVALID_VALUE
    if (l == r || b == t || n == f) return 0;
    float o[16]; ff_ident(o);
    o[0] = (float)(2 / (r - l)); o[5] = (float)(2 / (t - b)); o[10] = (float)(-2 / (f - n));
    o[12] = (float)(-(r + l) / (r - l)); o[13] = (float)(-(t + b) / (t - b)); o[14] = (float)(-(f + n) / (f - n));
    ff_mul(m, m, o); return 1;
}
static inline int ff_frustum(float *m, double l, double r, double b, double t, double n, double f) {
    if (n <= 0 || f <= 0 || l == r || b == t || n == f) return 0;
    float o[16]; memset(o, 0, sizeof o);
    o[0] = (float)(2 * n / (r - l)); o[5] = (float)(2 * n / (t - b)); o[8] = (float)((r + l) / (r - l)); o[9] = (float)((t + b) / (t - b));
    o[10] = (float)(-(f + n) / (f - n)); o[11] = -1; o[14] = (float)(-2 * f * n / (f - n));
    ff_mul(m, m, o); return 1;
}
static inline int ff_env_index(uint32_t mode) { return mode == FF_MODULATE ? 0 : mode == FF_REPLACE ? 1 : mode == FF_DECAL ? 2 : mode == FF_BLEND ? 3 : mode == FF_ADD ? 4 : -1; }   // the shader's u_env.y
// What a texture's base format gives the environment: 1 colour, 2 alpha (GL 1.5's table 3.15 treats a missing one as the fragment's own)
static inline int ff_base(uint32_t ifmt) {
    switch (ifmt) {
        case 0x1906: case 0x803C: return 2;                                                                       // ALPHA, ALPHA8
        case 0x1907: case 0x8051: case 0x8D62: case 0x1909: case 0x8040: case 0x83F0: case 0x8229: case 0x822B: return 1;   // RGB, RGB8, RGB565, LUMINANCE, LUMINANCE8, DXT1 RGB, R8, RG8
        default: return 3;
    }
}
static inline uint32_t ff_es_ifmt(uint32_t ifmt) { return ifmt == 0x803C ? 0x1906 : ifmt == 0x8040 ? 0x1909 : ifmt == 0x8045 ? 0x190A : ifmt; }   // ALPHA8, LUMINANCE8, LUMINANCE8_ALPHA8: OpenGL ES has their unsized names
// A primitive OpenGL ES lacks: what draws the same vertices in the same order, or 4 (GL_TRIANGLES) with ff_quads' indices for GL_QUADS
static inline uint32_t ff_prim(uint32_t mode, int *quads) { *quads = mode == 7; return mode == 7 ? 4 : mode == 8 /* QUAD_STRIP */ ? 5 : mode == 9 /* POLYGON */ ? 6 : mode; }
// GL_QUADS of n vertices (its whole quads) as triangles: 6 indices each into out; src NULL: the vertices from first on, else indices of size bytes each. Returns the number written
static inline int ff_quads(uint32_t *out, int first, int n, const void *src, int size) {
    static const uint8_t v[6] = {0, 1, 2, 0, 2, 3}; int k = 0;
    for (int q = 0; q + 4 <= n; q += 4) for (int i = 0; i < 6; i++) {
        int at = q + v[i]; uint16_t s; uint32_t w;
        if (!src) out[k++] = (uint32_t)(first + at);
        else if (size == 1) out[k++] = ((const uint8_t *)src)[at];
        else if (size == 2) { memcpy(&s, (const uint8_t *)src + 2 * at, 2); out[k++] = s; }
        else { memcpy(&w, (const uint8_t *)src + 4 * at, 4); out[k++] = w; }
    }
    return k;
}
// Attributes 0 (vertex), 3 (colour) and 8 (texture coordinates): NVIDIA's aliased numbers. u_env: texturing on, environment (ff_env_index), ff_base's bits; u_at: alpha test on, its function less GL_NEVER
#define FF_VS "#version 300 es\n" \
    "layout(location = 0) in highp vec4 a_pos;\nlayout(location = 3) in highp vec4 a_col;\nlayout(location = 8) in highp vec4 a_tc;\n" \
    "uniform highp mat4 u_mvp;\nuniform highp mat4 u_tm;\nuniform highp float u_ps;\nout highp vec4 v_col;\nout highp vec4 v_tc;\n" \
    "void main() { gl_Position = u_mvp * a_pos; v_col = clamp(a_col, 0.0, 1.0); v_tc = u_tm * a_tc; gl_PointSize = u_ps; }\n"
#define FF_FS "#version 300 es\nprecision highp float;\nprecision highp int;\n" \
    "in vec4 v_col;\nin vec4 v_tc;\nuniform sampler2D u_tex;\nuniform ivec3 u_env;\nuniform vec4 u_envc;\nuniform ivec2 u_at;\nuniform float u_ref;\nlayout(location = 0) out vec4 o_col;\n" \
    "void main() {\n  vec4 f = v_col;\n  if (u_env.x != 0) {\n" \
    "    vec4 x = texture(u_tex, v_tc.xy / (v_tc.w != 0.0 ? v_tc.w : 1.0));\n    bool hc = (u_env.z & 1) != 0, ha = (u_env.z & 2) != 0;\n    vec3 c = f.rgb; float a = f.a;\n" \
    "    if (u_env.y == 1) { if (hc) c = x.rgb; if (ha) a = x.a; }\n" \
    "    else if (u_env.y == 2) { if (hc) c = mix(f.rgb, x.rgb, ha ? x.a : 1.0); }\n" \
    "    else { if (hc) c = u_env.y == 3 ? mix(f.rgb, u_envc.rgb, x.rgb) : u_env.y == 4 ? f.rgb + x.rgb : f.rgb * x.rgb; if (ha) a = f.a * x.a; }\n" \
    "    f = clamp(vec4(c, a), 0.0, 1.0);\n  }\n" \
    "  if (u_at.x != 0) {\n    int k = u_at.y; float r = u_ref;\n" \
    "    bool ok = k == 0 ? false : k == 1 ? f.a < r : k == 2 ? f.a == r : k == 3 ? f.a <= r : k == 4 ? f.a > r : k == 5 ? f.a != r : k == 6 ? f.a >= r : true;\n    if (!ok) discard;\n  }\n" \
    "  o_col = f;\n}\n"
#endif
