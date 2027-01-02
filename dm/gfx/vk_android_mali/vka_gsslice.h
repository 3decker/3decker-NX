// 3DECKER-NX: a geometry shader that only picks the layer, on a GPU driver without geometry shaders (DM_VK_GS_LAYER). PanVK on a Mali-G52, G57 or G68 and the malisx2 driver on a
// G57 have none, and the replay skips every draw that has one. Unreal Engine 4 fills the slices of its volume textures that way: one instance a slice, the vertex shader hands the slice on
// as the bits of an output component and the geometry shader (WriteToSliceMainGS) copies its triangle and makes that component the layer. The first of them is the 32x32x32 colour-grading
// table, through which the whole scene is drawn: with it empty the scene is black and only the interface, drawn after it, shows.
//   - vka_spv_gs_slice runs such a shader on paper: three vertices out, vertex k a copy of vertex k in, the layer the bits of one component. Anything else: 0, with the reason.
//   - vka_spv_vs_slice makes the vertex shader draw only the layer in a push constant: a vertex whose component holds another one goes outside the clip volume, and its two neighbours with
//     it, as the three hold the same. vka_draw.c draw_layers makes the draw once per layer, over the targets from that layer on. The vertex shader writes no layer: PanVK has
//     shaderOutputLayer only from the Mali-G610's generation on, and Arm's driver stops at 8 (vka_vslayers.h).
// The Metal builder folds the same shaders (dm/gfx/tools/dmsh_build.py gs_slice). Plain C: dm/tools/tests/test_gs_slice.py
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
enum { GSL_POS = 32, GSL_LAYER = 33, GSL_IGN = 34, GSL_BAD = 35, GSL_NL = 36, GSL_ALL = 4 };   // what an input or an output is: a location 0-31, or one of these; GSL_ALL: its four components
enum { GSL_UNK, GSL_CONST, GSL_COMP, GSL_PIN, GSL_POUT, GSL_FLT, GSL_SPEC, GSL_HALFW, GSL_GLZ };   // a value: not known, an integer or boolean constant, an input component; a pointer into the inputs, the outputs;
   // a float constant, a specialization boolean, half the position's w, its z by the GL depth rule
typedef struct { uint8_t k, v, loc, comp; uint32_t c; } gsl_val;    // v: the vertex of an input; c: a constant's value, a variable's id
typedef struct { uint32_t op, a, b; uint8_t loc, blk; } gsl_def;    // blk: a struct whose member 0 is the position
static int gsl_const(const gsl_val *x, uint32_t id, uint32_t bound, uint32_t *c) { if (id >= bound || x[id].k != GSL_CONST) return 0; *c = x[id].c; return 1; }
// The library's GL depth step (vk_android_spv.py gl_depth: z = spec ? fma(z, 0.5, w * 0.5) : z before each vertex) counts as the copy: the constant goes to the last stage before the pixels
// (vka_pso.c), which is the vertex shader once this one is out.
// 1 + 4 * the location + the component whose bits the geometry shader w[n] makes the layer; 0: not such a shader (why in err)
static int vka_spv_gs_slice(const uint32_t *w, size_t n, char *err, size_t errn) {
#define GSL_NO(...) do { snprintf(err, errn, __VA_ARGS__); goto out; } while (0)
    int got = 0, sl = 0; uint32_t ep = 0, fn = 0, emits = 0, outv = 0, tri = 0, strip = 0, inv = 1; size_t start = 0, steps = 0;
    gsl_def *D = NULL; gsl_val *X = NULL, *M = NULL, O[GSL_NL][4]; size_t *L = NULL; uint8_t wr[GSL_NL] = {0};
    if (errn) err[0] = 0;
    memset(O, 0, sizeof O);
    if (n < 5 || w[0] != 0x07230203 || w[3] > 1u << 22) GSL_NO("not SPIR-V");
    const uint32_t B = w[3];
    D = calloc(B, sizeof *D); X = calloc(B, sizeof *X); M = calloc(B, sizeof *M); L = calloc(B, sizeof *L); if (!D || !X || !M || !L) GSL_NO("out of memory");
    for (uint32_t i = 0; i < B; i++) D[i].loc = GSL_BAD;
    for (size_t i = 5; i < n;) {
        const uint32_t *p = w + i, len = *p >> 16, op = *p & 0xffff; if (!len || i + len > n) GSL_NO("a bad instruction");
#define GSL_ID(k) (len > (k) && p[k] < B ? p[k] : 0)
        if (op == 15 && len >= 3) { if (ep || p[1] != 3) GSL_NO("not one geometry entry point"); ep = p[2]; }
        if (op == 16 && len >= 3) { if (p[2] == 22) tri = 1; if (p[2] == 29) strip = 1; if (p[2] == 26 && len > 3) outv = p[3]; if (p[2] == 0 && len > 3) inv = p[3]; }
        if (op == 71 && len >= 4) { gsl_def *d = &D[GSL_ID(1)];   // a variable's decorations
            if (p[2] == 30) d->loc = p[3] < 32 ? (uint8_t)p[3] : GSL_BAD;
            if (p[2] == 31 && p[3]) GSL_NO("an input or output that starts past its first component");
            if (p[2] == 11) d->loc = p[3] == 0 ? GSL_POS : p[3] == 9 ? GSL_LAYER : p[3] == 1 ? GSL_IGN : GSL_BAD; }
        if (op == 72 && len >= 5 && p[2] == 0 && p[3] == 11 && p[4] == 0) D[GSL_ID(1)].blk = 1;
        if (op >= 19 && op <= 33 && len >= 2) { gsl_def *d = &D[GSL_ID(1)]; d->op = op; d->a = len > 2 ? p[2] : 0; d->b = len > 3 ? p[3] : 0; }
        if (op == 59 && len >= 4) { gsl_def *d = &D[GSL_ID(2)]; d->op = op; d->a = p[1]; d->b = p[3]; if (len > 4 && GSL_ID(4)) M[GSL_ID(2)] = X[GSL_ID(4)]; }
        if (op == 41 || op == 42) X[GSL_ID(2)] = (gsl_val){.k = GSL_CONST, .c = op == 41};
        if (op == 43 && len == 4 && D[GSL_ID(1)].op == 21) X[GSL_ID(2)] = (gsl_val){.k = GSL_CONST, .c = p[3]};
        if (op == 43 && len == 4 && D[GSL_ID(1)].op == 22) X[GSL_ID(2)] = (gsl_val){.k = GSL_FLT, .c = p[3]};
        if (op == 48 || op == 49) X[GSL_ID(2)] = (gsl_val){.k = GSL_SPEC};
        if (op == 54 && len >= 3) fn = p[2];
        if (op == 248) { L[GSL_ID(1)] = i; if (fn == ep && !start) start = i; }
        i += len;
    }
    if (!start) GSL_NO("no entry function");
    if (!tri || !strip || outv < 3 || inv > 1) GSL_NO("not triangles in, one strip out");
    for (size_t i = start; i < n && steps++ < 100000;) {
        const uint32_t *p = w + i, len = *p >> 16, op = *p & 0xffff; uint32_t c = 0; size_t to = 0;
        switch (op) {
        case 0: case 8: case 317: case 247: case 248: case 59: break;   // (a variable's start value was read above)
        case 249: to = L[GSL_ID(1)]; if (!to) GSL_NO("a jump to nowhere"); break;
        case 250: if (len < 4 || !gsl_const(X, p[1], B, &c)) GSL_NO("a branch on what it reads"); to = L[c ? GSL_ID(2) : GSL_ID(3)]; if (!to) GSL_NO("a jump to nowhere"); break;
        case 253: if (emits != 3) GSL_NO("%u vertices out, not 3", emits); got = sl; goto out;
        case 65: case 66: {   // a pointer into the vertices' inputs [vertex][, member][, component], or into an output [member][, component]
            uint32_t v = GSL_ID(3), r = GSL_ID(2), t, k = 4; gsl_val q = {.comp = GSL_ALL}; if (len < 4) GSL_NO("a bad instruction");
            if (D[v].op != 59) break;
            t = D[v].a < B ? D[D[v].a].b : 0; q.loc = D[v].loc;
            if (D[v].b == 1) {
                if (t >= B || D[t].op != 28 || !gsl_const(X, GSL_ID(4), B, &c) || len < 5) break;   // (not an array of vertices, or a vertex not known here)
                if (c > 2) GSL_NO("a vertex past the third");
                q.k = GSL_PIN; q.v = (uint8_t)c; t = D[t].a; k = 5;
            } else if (D[v].b == 3) q.k = GSL_POUT;
            else break;
            if (t < B && D[t].op == 30) { if (len <= k || !gsl_const(X, GSL_ID(k), B, &c)) GSL_NO("a block member not known here"); q.loc = !c && D[t].blk ? GSL_POS : q.k == GSL_PIN || (c == 1 && D[t].blk) ? GSL_IGN : GSL_BAD; k++; }
            else if (t >= B || D[t].op != 23 || D[t].b != 4) q.loc = q.loc == GSL_IGN ? GSL_IGN : GSL_BAD;
            if (len > k) { if (!gsl_const(X, GSL_ID(k), B, &c) || c > 3) GSL_NO("a component not known here"); q.comp = (uint8_t)c; }
            X[r] = q; break; }
        case 61: {
            uint32_t v = GSL_ID(3), r = GSL_ID(2); gsl_val q = X[v]; X[r] = (gsl_val){0};
            if (D[v].op == 59 && D[v].b != 1 && D[v].b != 3) X[r] = M[v];
            else if (q.k == GSL_PIN && q.loc <= GSL_POS) { q.k = GSL_COMP; X[r] = q; }
            else if ((q.k == GSL_POUT && q.loc <= GSL_POS) || (D[v].op == 59 && D[v].b == 3 && D[v].loc <= GSL_POS)) {   // what this vertex wrote
                const gsl_val *y = O[q.k ? q.loc : D[v].loc]; if (q.k && q.comp < 4) { X[r] = y[q.comp]; break; }
                int ok = 1; for (uint8_t j = 0; j < 4; j++) ok &= y[j].k == GSL_COMP && y[j].comp == j && y[j].v == y[0].v && y[j].loc == y[0].loc;
                if (ok) { X[r] = y[0]; X[r].comp = GSL_ALL; }
            }
            break; }
        case 62: {
            uint32_t v = GSL_ID(1); gsl_val q = X[v], s = X[GSL_ID(2)];
            if (D[v].op == 59) {
                if (D[v].b == 7 || D[v].b == 6) { M[v] = s; break; }
                if (D[v].b != 3) GSL_NO("it writes memory");
                q = (gsl_val){.k = GSL_POUT, .loc = D[v].loc, .comp = D[v].loc == GSL_LAYER ? 0 : GSL_ALL};
            }
            if (q.k != GSL_POUT) GSL_NO("a write this does not follow");
            if (q.loc == GSL_IGN) break;
            if (q.loc == GSL_BAD) GSL_NO("an output other than the position, the layer and the vertex's own");
            if (q.comp == GSL_ALL) for (uint8_t j = 0; j < 4; j++) { gsl_val e = s; if (s.k != GSL_COMP || s.comp != GSL_ALL) e.k = GSL_UNK; e.comp = j; O[q.loc][j] = e; }
            else O[q.loc][q.comp] = s;
            wr[q.loc] |= q.comp == GSL_ALL ? 15 : (uint8_t)(1 << q.comp);
            break; }
        case 124: case 83: X[GSL_ID(2)] = X[GSL_ID(3)]; break;   // (the same bits)
        case 81: { gsl_val q = X[GSL_ID(3)]; if (q.k == GSL_COMP && q.comp == GSL_ALL && len == 5 && p[4] < 4) q.comp = (uint8_t)p[4]; else q.k = GSL_UNK; X[GSL_ID(2)] = q; break; }
        case 80: { gsl_val q = X[GSL_ID(3)]; int ok = len == 7 && q.k == GSL_COMP;
            for (uint32_t j = 0; ok && j < 4; j++) { gsl_val e = X[GSL_ID(3 + j)]; ok = e.k == GSL_COMP && e.v == q.v && e.loc == q.loc && e.comp == j; }
            q.comp = GSL_ALL; if (!ok) q.k = GSL_UNK; X[GSL_ID(2)] = q; break; }
        case 82: { gsl_val a = X[GSL_ID(3)], q = X[GSL_ID(4)]; if (len != 6 || a.k != GSL_COMP || q.k != GSL_COMP || q.comp != GSL_ALL || a.v != q.v || a.loc != q.loc || a.comp != p[5]) q.k = GSL_UNK; X[GSL_ID(2)] = q; break; }
#define GSL_IS(x, C) ((x).k == GSL_COMP && (x).loc == GSL_POS && (x).comp == (C))
#define GSL_HALF(x) ((x).k == GSL_FLT && (x).c == 0x3f000000u)
        case 133: { gsl_val a = X[GSL_ID(3)], b = X[GSL_ID(4)], q = {0}; if (GSL_IS(a, 3) && GSL_HALF(b)) { q.k = GSL_HALFW; q.v = a.v; } X[GSL_ID(2)] = q; break; }
        case 12: { gsl_val a = X[GSL_ID(5)], h = X[GSL_ID(6)], b = X[GSL_ID(7)], q = {0}; if (len == 8 && p[4] == 50 && GSL_IS(a, 2) && GSL_HALF(h) && b.k == GSL_HALFW && b.v == a.v) { q.k = GSL_GLZ; q.v = a.v; } X[GSL_ID(2)] = q; break; }
        case 169: { gsl_val a = X[GSL_ID(4)], b = X[GSL_ID(5)], q = {0}; if (X[GSL_ID(3)].k == GSL_SPEC && a.k == GSL_GLZ && GSL_IS(b, 2) && a.v == b.v) q = b; X[GSL_ID(2)] = q; break; }
#undef GSL_HALF
#undef GSL_IS
        case 218: {
            if (emits > 2) GSL_NO("more than 3 vertices out");
            if (wr[GSL_POS] != 15 || !wr[GSL_LAYER]) GSL_NO("a vertex without its position or its layer");
            for (int l = 0; l <= GSL_POS; l++) for (int j = 0; j < 4; j++) if (wr[l] >> j & 1) { const gsl_val *o = &O[l][j];
                if (o->k != GSL_COMP || o->v != emits || o->loc != l || o->comp != j) GSL_NO("vertex %u is not a copy of its own (%s %d, component %d)", emits, l == GSL_POS ? "position" : "output", l, j); }
            const gsl_val *y = &O[GSL_LAYER][0];
            if (y->k != GSL_COMP || y->v != emits || y->loc >= 32 || y->comp > 3) GSL_NO("its layer is not the bits of an input component");
            int s = 1 + 4 * y->loc + y->comp; if (sl && s != sl) GSL_NO("its vertices take their layer from different components"); sl = s;
            emits++; memset(O, 0, sizeof O); break; }   // (the outputs are undefined after it)
        case 219: if (emits != 3) GSL_NO("a strip of %u vertices", emits); break;
        case 57: case 63: case 64: case 99: case 246: case 251: case 252: case 254: case 255: GSL_NO("instruction %u", op);
        default: if ((op >= 220 && op <= 242) || op > 400) GSL_NO("instruction %u", op); X[GSL_ID(2)] = (gsl_val){0};   // a value this does not follow: refused where it would matter
        }
        i = to ? to : i + len;
    }
    GSL_NO("no end");
out:
    free(D); free(X); free(M); free(L); return got;
#undef GSL_ID
#undef GSL_NO
}
// The vertex shader w[n] that draws only the layer in the int at byte 0 of its push constants, its own layer the bits of the output component slice names (vka_spv_gs_slice's answer):
// malloc'd, *on words; NULL: not made (why in err)
static uint32_t *vka_spv_vs_slice(const uint32_t *w, size_t n, int slice, size_t *on, char *err, size_t errn) {
#define GSL_NO(...) do { snprintf(err, errn, __VA_ARGS__); free(blk); free(ty); free(o); return NULL; } while (0)
    uint8_t *blk = NULL; uint32_t *ty = NULL, *o = NULL; const uint32_t loc = (uint32_t)(slice - 1) / 4, comp = (uint32_t)(slice - 1) & 3; *on = 0;
    if (n < 5 || w[0] != 0x07230203 || w[3] > 1u << 22 || slice < 1) GSL_NO("not SPIR-V");
    const uint32_t B = w[3]; uint32_t ep = 0, fn = 0, tf = 0, tv = 0, ti = 0, tb = 0, lv = 0, lvt = 0, pos = 0, post = 0, isblk = 0, nret = 0;
    blk = calloc(B, 1); ty = calloc(B, 4); if (!blk || !ty) GSL_NO("out of memory");   // blk: 1 a struct with the position first, 2 the position itself, 4 the output at the location; ty: what a pointer type points to
    for (size_t i = 5; i < n;) {
        const uint32_t *p = w + i, len = *p >> 16, op = *p & 0xffff; if (!len || i + len > n) GSL_NO("a bad instruction");
#define GSL_ID(k) (len > (k) && p[k] < B ? p[k] : 0)
        if (op == 15 && len >= 3) { if (ep || p[1]) GSL_NO("not one vertex entry point"); ep = p[2]; }
        if (op == 72 && len >= 5 && !p[2] && p[3] == 11 && !p[4]) blk[GSL_ID(1)] |= 1;
        if (op == 71 && len >= 4 && p[2] == 11 && !p[3]) blk[GSL_ID(1)] |= 2;
        if (op == 71 && len >= 4 && p[2] == 30 && p[3] == loc) blk[GSL_ID(1)] |= 4;
        if (op == 71 && len >= 4 && p[2] == 31 && p[3]) GSL_NO("an output that starts past its first component");
        if (op == 20 && len >= 2) tb = p[1];
        if (op == 21 && len >= 4 && p[2] == 32 && (!ti || p[3])) ti = p[1];
        if (op == 22 && len >= 3 && p[2] == 32) tf = p[1];
        if (op == 23 && len >= 4 && p[2] == tf && p[3] == 4) tv = p[1];
        if (op == 32 && len >= 4) ty[GSL_ID(1)] = p[3];
        if (op == 59 && len >= 4) { uint32_t v = GSL_ID(2), t = ty[GSL_ID(1)];
            if (p[3] == 9) GSL_NO("it has push constants");
            if (p[3] == 3 && blk[v] & 4) { lv = v; lvt = t; }
            if (p[3] == 3 && (blk[v] & 2 || (t < B && blk[t] & 1))) { pos = v; post = t; isblk = !(blk[v] & 2); } }
        if (op == 54 && len >= 3) fn = p[2];
        if (op == 253 && fn == ep) nret++;
        i += len;
    }
    if (!ep || !tf || !tv || !pos || !nret || (!isblk && post != tv)) GSL_NO("its position has a form this does not take");
    if (!lv || lvt != tv) GSL_NO("no output at location %u for the layer", loc);
    o = malloc((n + 80 + 100 * (size_t)nret) * 4); if (!o) GSL_NO("out of memory");
    uint32_t id = B, st = id++, pst = id++, pv = id++, pi = id++, pf = id++, po = id++, c0 = id++, cc = id++, f0 = id++, fm = id++, bt = tb ? tb : id++, it = ti ? ti : id++; size_t k = 5; int types = 0, deco = 0; memcpy(o, w, 20);
#define GSL(...) do { const uint32_t t_[] = {__VA_ARGS__}; memcpy(o + k, t_, sizeof t_); o[k] |= (uint32_t)(sizeof t_ / 4) << 16; k += sizeof t_ / 4; } while (0)
    fn = 0;
    for (size_t i = 5; i < n;) {
        const uint32_t *p = w + i, len = *p >> 16, op = *p & 0xffff;
        if (!deco && (op == 71 || op == 72)) { deco = 1; GSL(71, st, 2); GSL(72, st, 0, 35, 0); }   // Block, Offset 0
        if (op == 54) {
            fn = p[2];
            if (!types++) {
                if (!tb) GSL(20, bt);
                if (!ti) GSL(21, it, 32, 1);
                GSL(30, st, it); GSL(32, pst, 9, st); GSL(59, pst, pv, 9); GSL(32, pi, 9, it); GSL(32, pf, 3, tf); if (isblk) GSL(32, po, 3, tv);
                GSL(43, it, c0, 0); GSL(43, it, cc, comp); GSL(43, tf, f0, 0); GSL(43, tf, fm, 0xbf800000u);
            }
        }
        if (op == 253 && fn == ep) {   // the vertex's layer another than the one drawn: (0, 0, 0, -1), outside the clip volume
            uint32_t a = id, b = a + 1, lb = a + 2, q = a + 3, r = a + 4, same = a + 5, pp = isblk ? a + 6 : pos, old = a + 7, now = a + 16; id += 17;
            GSL(65, pi, a, pv, c0); GSL(61, it, b, a); GSL(65, pf, lb, lv, cc); GSL(61, tf, q, lb); GSL(124, it, r, q); GSL(170, bt, same, r, b);
            if (isblk) GSL(65, po, pp, pos, c0);
            GSL(61, tv, old, pp);
            for (uint32_t j = 0; j < 4; j++) { GSL(81, tf, a + 8 + j, old, j); GSL(169, tf, a + 12 + j, same, a + 8 + j, j == 3 ? fm : f0); }
            GSL(80, tv, now, a + 12, a + 13, a + 14, a + 15); GSL(62, pp, now);
        }
        memcpy(o + k, p, len * 4);
        if (op == 15 && w[1] >= 0x10400) { o[k] += 1u << 16; o[k + len] = pv; k++; }   // SPIR-V 1.4 lists every global of the entry point
        k += len; i += len;
    }
#undef GSL
#undef GSL_ID
#undef GSL_NO
    free(blk); free(ty); o[3] = id; *on = k; return o;
}
