// 3DECKER-NX: from peanuts-native #3154 by stiben7 (GPL-3.0-or-later), as it is there; the end of the file (vkgs_desktop) is ours
// PEANUTS: what the Android GL layer changes in a desktop GL game's GLSL before the system's OpenGL ES compiler gets it (vka_gl.c glShaderSource). NVIDIA's compiler, which the
// game was written against, accepts these and the ES compilers do not; the Mac's offline translation makes the same changes (dm/gfx/tools/gl_shaders.py fixups):
//   · a plain output declaration of gl_Position, also through a macro (Digimon Story Cyber Sleuth's built-in sprite shader: `#define vPosition gl_Position`, then
//     `out float4 vPosition;`): Adreno's compiler stops at "'gl_Position' : reserved built-in name". The declaration goes; the built-in is the same output
//   · the GLSL ES 1.0 texture functions in GLSL ES 3.x code (texture2D, textureCube and their Lod / Proj forms; 89 of Digimon's fragment shaders): the ES 3 names
//   · textureOffset with an offset that is not a constant expression (Digimon's built-in FXAA shader; ES wants a constant: "'textureOffset' : offset must be constant"):
//     texture(s, (P) + vec2(offset) / vec2(textureSize(s, 0))), the same texel at level 0
// Free of GL's headers so the Mac's unit test (dm/host/tests/t_android_glsl_fix.c) can check it
#ifndef VKA_GLSL_FIX_H
#define VKA_GLSL_FIX_H
#include <stdlib.h>
#include <string.h>

static inline int vkgs_word(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_'; }
static inline const char *vkgs_skip_blank(const char *p, const char *e) { while (p < e && (*p == ' ' || *p == '\t')) p++; return p; }
static inline int vkgs_is(const char *p, const char *e, const char *w) { size_t n = strlen(w); return (size_t)(e - p) >= n && !memcmp(p, w, n) && (p + n == e || !vkgs_word(p[n])); }

// #version 3xx es (GLSL ES 3.00 to 3.20): the ES 1.0 texture functions are gone there
static inline int vkgs_es3(const char *s, size_t n) {
    const char *e = s + n, *p = s;
    while (p < e) {
        const char *l = vkgs_skip_blank(p, e);
        if (vkgs_is(l, e, "#version")) {
            l = vkgs_skip_blank(l + 8, e);
            int v = 0; while (l < e && *l >= '0' && *l <= '9') v = v * 10 + (*l++ - '0');
            l = vkgs_skip_blank(l, e);
            return v >= 300 && v < 400 && vkgs_is(l, e, "es");
        }
        const char *nl = memchr(p, '\n', (size_t)(e - p)); if (!nl) break; p = nl + 1;
    }
    return 0;
}

// The textureOffset calls whose offset names a variable (anything but the [iu]vecN constructors) rewritten (see above). Returns a new string (malloc'd) or NULL when none
static inline int vkgs_has_variable(const char *a, const char *e) {
    for (const char *p = a; p < e;) {
        if (vkgs_word(*p) && !(*p >= '0' && *p <= '9')) {
            const char *w = p; while (p < e && vkgs_word(*p)) p++;
            size_t l = (size_t)(p - w);
            int ctor = (l == 4 && !memcmp(w, "vec", 3)) || (l == 5 && (w[0] == 'i' || w[0] == 'u') && !memcmp(w + 1, "vec", 3));
            if (ctor && w[l - 1] >= '2' && w[l - 1] <= '4') continue;
            return 1;
        }
        if (*p >= '0' && *p <= '9') { while (p < e && (vkgs_word(*p) || *p == '.')) p++; continue; }   // a number (1, 0.5, 2u, 1e3)
        p++;
    }
    return 0;
}
static inline const char *vkgs_trim(const char **a, const char *e) { while (*a < e && (**a == ' ' || **a == '\t' || **a == '\n' || **a == '\r')) (*a)++; while (e > *a && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\n' || e[-1] == '\r')) e--; return e; }
static inline char *vkgs_fix_offsets(const char *s, size_t n, int *changes) {
    const char *e = s + n; size_t cap = n + 1, len = 0; char *out = NULL; const char *from = s;
    #define VKGS_PUT(src, l) do { size_t l_ = (l); if (len + l_ + 1 > cap || !out) { size_t nc = (cap + l_) * 2; char *nb = realloc(out, nc); if (!nb) { free(out); return NULL; } out = nb; cap = nc; } memcpy(out + len, (src), l_); len += l_; } while (0)
    static const char kw[] = "textureOffset";
    for (const char *c = s; c + sizeof kw - 1 < e; c++) {
        if (memcmp(c, kw, sizeof kw - 1) || (c > s && vkgs_word(c[-1])) || vkgs_word(c[sizeof kw - 1])) continue;
        const char *q = vkgs_skip_blank(c + sizeof kw - 1, e);
        if (q >= e || *q != '(') continue;
        const char *arg[4], *aend[4]; int na = 0, depth = 0; const char *k = q, *start = q + 1, *close = NULL;
        for (; k < e; k++) {
            if (*k == '(') depth++;
            else if (*k == ')') { if (--depth == 0) { if (na < 4) { arg[na] = start; aend[na++] = k; } close = k; break; } }
            else if (*k == ',' && depth == 1) { if (na < 4) { arg[na] = start; aend[na++] = k; } start = k + 1; }
        }
        if (!close || na != 3 || !vkgs_has_variable(arg[2], aend[2])) continue;
        for (int i = 0; i < 3; i++) aend[i] = vkgs_trim(&arg[i], aend[i]);
        VKGS_PUT(from, (size_t)(c - from));
        VKGS_PUT("texture(", 8); VKGS_PUT(arg[0], (size_t)(aend[0] - arg[0])); VKGS_PUT(", (", 3); VKGS_PUT(arg[1], (size_t)(aend[1] - arg[1]));
        VKGS_PUT(") + vec2(", 9); VKGS_PUT(arg[2], (size_t)(aend[2] - arg[2])); VKGS_PUT(") / vec2(textureSize(", 21); VKGS_PUT(arg[0], (size_t)(aend[0] - arg[0])); VKGS_PUT(", 0)))", 6);
        (*changes)++; from = close + 1; c = close;
    }
    if (!out) return NULL;
    VKGS_PUT(from, (size_t)(e - from));
    out[len] = 0;
    #undef VKGS_PUT
    return out;
}

// The source fixed (malloc'd, NUL-ended; *changes: the number of changes) or NULL when nothing changes or no memory
static inline char *vkgs_fix(const char *s, size_t n, int *changes) {
    *changes = 0;
    const char *e = s + n;
    // the names standing for gl_Position: itself and every `#define NAME gl_Position`
    enum { NALIAS = 8 }; const char *alias[NALIAS]; size_t alen[NALIAS]; int na = 0;
    alias[na] = "gl_Position"; alen[na++] = 11;
    for (const char *p = s; p < e;) {
        const char *l = vkgs_skip_blank(p, e);
        if (vkgs_is(l, e, "#define")) {
            const char *a = vkgs_skip_blank(l + 7, e), *b = a; while (b < e && vkgs_word(*b)) b++;
            const char *v = vkgs_skip_blank(b, e);
            if (b > a && vkgs_is(v, e, "gl_Position") && na < NALIAS) { alias[na] = a; alen[na++] = (size_t)(b - a); }
        }
        const char *nl = memchr(p, '\n', (size_t)(e - p)); if (!nl) break; p = nl + 1;
    }
    static const char *const old_tex[][2] = {{"texture3DLod", "textureLod"}, {"texture3D", "texture"}, {"texture2DLod", "textureLod"}, {"textureCubeLod", "textureLod"}, {"texture2DProj", "textureProj"}, {"texture2D", "texture"}, {"textureCube", "texture"}};
    int es3 = vkgs_es3(s, n);
    char *out = malloc(n + 1); if (!out) return NULL;   // every change makes the text shorter
    char *o = out;
    for (const char *p = s; p < e;) {
        const char *nl = memchr(p, '\n', (size_t)(e - p)); const char *le = nl ? nl + 1 : e;
        // `out [precision] TYPE NAME;` with NAME one of the gl_Position names: the line goes
        const char *l = vkgs_skip_blank(p, e);
        if (vkgs_is(l, le, "out")) {
            const char *q = vkgs_skip_blank(l + 3, le);
            if (vkgs_is(q, le, "highp") || vkgs_is(q, le, "mediump") || vkgs_is(q, le, "lowp")) { while (q < le && vkgs_word(*q)) q++; q = vkgs_skip_blank(q, le); }
            const char *t = q; while (q < le && vkgs_word(*q)) q++;
            if (q > t) {
                q = vkgs_skip_blank(q, le);
                const char *nm = q; while (q < le && vkgs_word(*q)) q++;
                size_t nml = (size_t)(q - nm); q = vkgs_skip_blank(q, le);
                int hit = 0; for (int i = 0; i < na && !hit; i++) hit = nml == alen[i] && !memcmp(nm, alias[i], nml);
                if (hit && q < le && *q == ';') { if (nl) *o++ = '\n'; (*changes)++; p = le; continue; }
            }
        }
        // the line, with the ES 1.0 texture functions renamed in ES 3 code
        for (const char *c = p; c < le;) {
            int done = 0;
            if (es3 && (c == s || !vkgs_word(c[-1])))
                for (size_t k = 0; k < sizeof old_tex / sizeof *old_tex && !done; k++) {
                    size_t ol = strlen(old_tex[k][0]);
                    if ((size_t)(le - c) > ol && !memcmp(c, old_tex[k][0], ol) && !vkgs_word(c[ol]) && *vkgs_skip_blank(c + ol, le) == '(') {
                        size_t nlen = strlen(old_tex[k][1]); memcpy(o, old_tex[k][1], nlen); o += nlen; c += ol; (*changes)++; done = 1;
                    }
                }
            if (!done) *o++ = *c++;
        }
        p = le;
    }
    *o = 0;
    char *t2 = vkgs_fix_offsets(out, (size_t)(o - out), changes);
    if (t2) { free(out); out = t2; }
    if (!*changes) { free(out); return NULL; }
    return out;
}

// 3DECKER-NX: the source defines gl_FragColor itself, for an output of its own. Ours beside it is the error "new macro body must match the old macro body": FM24 Touch's shaders,
// whose game then stops itself (reports #6910, #6924)
static inline int vkgs_own_frag_color(const char *s, size_t n) {
    const char *e = s + n;
    for (const char *c = s; c < e;) {
        const char *w = vkgs_skip_blank(c, e), *nl = memchr(c, '\n', (size_t)(e - c));
        if (w < e && *w == '#') { w = vkgs_skip_blank(w + 1, e); if (vkgs_is(w, e, "define") && vkgs_is(vkgs_skip_blank(w + 6, e), e, "gl_FragColor")) return 1; }
        c = nl ? nl + 1 : e;
    }
    return 0;
}
// 3DECKER-NX begin: a desktop GLSL source (a #version line without "es": 1.10 to 4.60) for OpenGL ES 3.2's compiler, which refuses the version line itself: the line becomes
// ES 3.20's with the extensions and default precisions desktop GLSL has no need to name; up to 1.50 the names of GLSL 1.20 (attribute, varying,
// gl_FragColor, texture2D) become the newer ones. frag: the shader is a fragment shader. Returns a new string (malloc'd), or NULL when the source is no such one.
// What it does not translate (geometry of the language itself, such as an int where ES wants a float without the driver's implicit conversions) still fails in the driver
static inline char *vkgs_desktop(const char *s, size_t n, int frag) {
    const char *e = s + n, *p = s, *l = NULL; int v = 0;
    while (p < e) {   // the version line: comments and blank lines may stand before it
        const char *q = vkgs_skip_blank(p, e);
        if (vkgs_is(q, e, "#version")) { l = q; break; }
        const char *nl = memchr(p, '\n', (size_t)(e - p)); if (!nl) return NULL; p = nl + 1;
    }
    if (!l) return NULL;
    const char *q = vkgs_skip_blank(l + 8, e);
    while (q < e && *q >= '0' && *q <= '9') v = v * 10 + (*q++ - '0');
    q = vkgs_skip_blank(q, e);
    if (v < 110 || v > 460 ||  vkgs_is(q, e, "es")) return NULL;
    const char *rest = memchr(q, '\n', (size_t)(e - q)); rest = rest ? rest + 1 : e;
    static const char head[] = "#version 320 es\n#extension GL_EXT_shader_implicit_conversions : enable\n";
    // the default precisions come after the source's own #extension lines: ES wants those before anything that is no preprocessor line
    static const char prec[] = "precision highp float;precision highp int;precision highp sampler2D;precision highp samplerCube;precision highp sampler3D;precision highp sampler2DArray;"
                               "precision highp sampler2DShadow;precision highp samplerCubeShadow;precision highp sampler2DArrayShadow;precision highp isampler2D;precision highp usampler2D;"
                               "precision highp samplerBuffer;\n";
    int old = v < 330, frag_color = 0, varying = 0, attribute = 0;
    if (old) for (const char *c = rest; c < e; c++) if ((c == s || !vkgs_word(c[-1])) && vkgs_word(*c)) {
        frag_color |= vkgs_is(c, e, "gl_FragColor"); varying |= vkgs_is(c, e, "varying"); attribute |= vkgs_is(c, e, "attribute");
    }
    if (frag_color && vkgs_own_frag_color(s, n)) frag_color = 0;
    const char *body = rest;   // past the last #extension line
    for (const char *c = rest; c < e;) {
        const char *w = vkgs_skip_blank(c, e), *nl = memchr(c, '\n', (size_t)(e - c)); const char *le = nl ? nl + 1 : e;
        if (vkgs_is(w, e, "#extension")) body = le;
        c = le;
    }
    char extra[256] = "";
    if (frag && frag_color) strcat(extra, "out vec4 vkgs_FragColor;\n#define gl_FragColor vkgs_FragColor\n");
    if (varying) strcat(extra, frag ? "#define varying in\n" : "#define varying out\n");
    if (attribute && !frag) strcat(extra, "#define attribute in\n");
    size_t a = sizeof head - 1, b = (size_t)(body - rest), c = sizeof prec - 1, d = strlen(extra), f = (size_t)(e - body);
    char *out = malloc(a + b + c + d + f + 2); if (!out) return NULL;
    char *o = out; memcpy(o, head, a); o += a; memcpy(o, rest, b); o += b; if (b && o[-1] != '\n') *o++ = '\n';
    memcpy(o, prec, c); o += c; memcpy(o, extra, d); o += d; memcpy(o, body, f); o += f; *o = 0;
    return out;
}

// Three things in a GLSL ES 3.x source that the console's compiler took and a phone's does not. All were found by nxnative (seedds, MIT) in its notes on the games named:
//   · gl_FragColor in ES 3 code (LIMBO): an output of our own stands for it
//   · a swizzle of a number, 0.0.xxx (LIMBO): vec3(0.0)
//   · a default precision for sampler2DRect, which ES has not (the launcher of The Journey Down): the statement goes
// A new string (malloc'd), or NULL when the source has none
static inline char *vkgs_es3_odd(const char *s, size_t n, int frag) {
    if (!vkgs_es3(s, n)) return NULL;
    const char *e = s + n, *body = s; int color = 0, odd = 0;
    for (const char *c = s; c < e;) {   // body: after the last #version / #extension line
        const char *w = vkgs_skip_blank(c, e), *nl = memchr(c, '\n', (size_t)(e - c)); const char *le = nl ? nl + 1 : e;
        if (vkgs_is(w, e, "#version") || vkgs_is(w, e, "#extension")) body = le;
        c = le;
    }
    for (const char *c = s; c < e; c++) {
        if (c > s && vkgs_word(c[-1])) continue;
        color |= frag && vkgs_is(c, e, "gl_FragColor"); odd |= vkgs_is(c, e, "precision") || (*c >= '0' && *c <= '9');
    }
    if (color && vkgs_own_frag_color(s, n)) color = 0;
    if (!color && !odd) return NULL;
    static const char out_[] = "out highp vec4 vkgs_FragColor;\n#define gl_FragColor vkgs_FragColor\n";
    char *o = malloc(n * 3 + sizeof out_ + 1), *w = o; if (!o) return NULL;   // 0.0.xx (6) becomes vec2(0.0) (9): never three times as long
    int hits = 0;
    for (const char *c = s; c < e;) {
        if (c == body && color) { memcpy(w, out_, sizeof out_ - 1); w += sizeof out_ - 1; hits++; }
        int start = c == s || (!vkgs_word(c[-1]) && c[-1] != '.');
        if (start && c >= body && vkgs_is(c, e, "precision")) {
            const char *q = vkgs_skip_blank(c + 9, e); while (q < e && vkgs_word(*q)) q++;
            q = vkgs_skip_blank(q, e);
            if (vkgs_is(q, e, "sampler2DRect") || vkgs_is(q, e, "sampler2DRectShadow")) { const char *z = memchr(q, ';', (size_t)(e - q)); if (z) { c = z + 1; hits++; continue; } }
        }
        if (start && *c >= '0' && *c <= '9') {
            const char *q = c; while (q < e && *q >= '0' && *q <= '9') q++;
            if (q < e && *q == '.') {
                q++; while (q < e && *q >= '0' && *q <= '9') q++;
                const char *z = q; int k = 0;
                if (z < e && *z == '.') { z++; while (z < e && (*z == 'x' || *z == 'r')) { z++; k++; } }
                if (k >= 2 && k <= 4 && (z == e || !vkgs_word(*z))) {
                    memcpy(w, "vec", 3); w += 3; *w++ = (char)('0' + k); *w++ = '('; memcpy(w, c, (size_t)(q - c)); w += q - c; *w++ = ')'; c = z; hits++; continue;
                }
            }
            memcpy(w, c, (size_t)(q - c)); w += q - c; c = q; continue;
        }
        *w++ = *c++;
    }
    *w = 0;
    if (!hits) { free(o); return NULL; }
    return o;
}
// `void main() {...};`: a ';' after a function's body, which the console's compiler took and Adreno's calls a syntax error (Mega Man Legacy Collection's own files; from nx2android's
// strip_stray_semi, MIT). Each becomes a space. Tried only for a shader that did not compile. NULL: none
static inline char *vkgs_body_semi(const char *s, size_t n) {
    char *o = malloc(n + 1); if (!o) return NULL;
    memcpy(o, s, n); o[n] = 0;
    int depth = 0, hits = 0; size_t open = 0;
    #define VKGS_WS(c) ((c) == ' ' || (c) == '\t' || (c) == '\r' || (c) == '\n')
    for (size_t i = 0; i < n; i++) {
        if (o[i] == '/' && o[i + 1] == '/') { while (i < n && o[i] != '\n') i++; continue; }
        if (o[i] == '/' && o[i + 1] == '*') { i += 2; while (i + 1 < n && !(o[i] == '*' && o[i + 1] == '/')) i++; i++; continue; }
        if (o[i] == '{') { if (!depth++) open = i; }
        else if (o[i] == '}' && depth && !--depth) {
            size_t b = open, j = i + 1; while (b && VKGS_WS(o[b - 1])) b--;
            while (j < n && VKGS_WS(o[j])) j++;
            if (b && o[b - 1] == ')' && j < n && o[j] == ';') { o[j] = ' '; hits++; }
        }
    }
    #undef VKGS_WS
    if (!hits) { free(o); return NULL; }
    return o;
}
// mix() of two vectors by one bool, which the console's compiler took and ES has only for a bool a component (Layton's Mystery Journey, nxnative's notes): the same source with
// overloads that take it. Tried only for a shader that did not compile. NULL: no mix, or not GLSL ES 3.x
static inline char *vkgs_mix_bool(const char *s, size_t n) {
    if (!vkgs_es3(s, n)) return NULL;
    const char *e = s + n, *body = s; int has = 0, func = 0;
    for (const char *c = s; c < e; c++) if (c == s || !vkgs_word(c[-1])) has |= vkgs_is(c, e, "mix");
    if (!has) return NULL;
    for (const char *c = s; c < e;) {   // after the head: #lines and default precisions, up to the first other line
        const char *w = vkgs_skip_blank(c, e), *nl = memchr(c, '\n', (size_t)(e - c)); const char *le = nl ? nl + 1 : e;
        if (vkgs_is(w, e, "#version") || vkgs_is(w, e, "#extension")) { body = le; func = 0; }
        else if (!func && vkgs_is(w, e, "precision")) body = le;
        else if (w < le && *w != '\n' && *w != '\r' && *w != '#') func = 1;
        c = le;
    }
    #define VKGS_M(t) "highp " t " vkgs_mix(highp " t " a, highp " t " b, bool c) { return c ? b : a; }\n"
    #define VKGS_F(t, k) "highp " t " vkgs_mix(highp " t " a, highp " t " b, highp " k " c) { return mix(a, b, c); }\n"
    #define VKGS_B(t, k) "highp " t " vkgs_mix(highp " t " a, highp " t " b, " k " c) { return mix(a, b, c); }\n"
    static const char add[] = VKGS_M("float") VKGS_M("vec2") VKGS_M("vec3") VKGS_M("vec4") VKGS_F("float", "float") VKGS_F("vec2", "float") VKGS_F("vec3", "float") VKGS_F("vec4", "float")
        VKGS_F("vec2", "vec2") VKGS_F("vec3", "vec3") VKGS_F("vec4", "vec4") VKGS_B("vec2", "bvec2") VKGS_B("vec3", "bvec3") VKGS_B("vec4", "bvec4") "#define mix vkgs_mix\n";
    #undef VKGS_M
    #undef VKGS_F
    #undef VKGS_B
    size_t a = (size_t)(body - s), b = sizeof add - 1; char *o = malloc(n + b + 1); if (!o) return NULL;
    memcpy(o, s, a); memcpy(o + a, add, b); memcpy(o + a + b, body, n - a); o[n + b] = 0;
    return o;
}
// 3DECKER-NX end
#endif
