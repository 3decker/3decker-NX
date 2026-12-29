// vka_spv_rows (part of vka_spvpatch.c): buffer textures read directly. The console's fetch from a buffer texture names no size, so the translator cannot tell it from a 1D texture
// and reads a 2D texture instead, element x at (x & 0x3FFF, x >> 14). The replay then copies the buffer into an image of 16384-texel rows for every submission that reads it, between
// full barriers (vka_tbuf.c). A 2D slot that a module reads in no other way becomes a uniform texel buffer read at x: a view of the game's own memory, with no copy.
// Taken: a variable of set 0, one 2D float, int or uint texture (alone or combined with a sampler; no array, not multisampled), of which every load goes to texel fetches alone, each
// at such a pair: (x & 0x3FFF, x >> 14) of one x, or of two values not known to be the same (read at hi << 14 | lo, which is that element whatever they are), or half of it a constant.
// Not taken: a slot whose pairs are all constant (a 2D texture read at a fixed texel looks the same), and one with any other use (a size query, a sample).
// only (nonly of them): the bindings to take, NULL: all that can be. The bindings taken go to slots (at most max; the module is left alone beyond that)
enum { RO_Row = 0x3FFF, RO_Shift = 14, RO_DimBuffer = 5, RO_SampledBuffer = 46, RO_Lod = 2, RO_Deep = 32 };
enum { RO_VAR = 1, RO_LOAD, RO_IMAGE };
typedef struct { rl_mod m; uint32_t *own; uint8_t *kind; size_t *prev; } ro_t;   // own[id]: the variable a load or image comes from; prev[word]: the instruction before the one there
static int ro_const(const ro_t *s, uint32_t id, uint32_t *v) {
    if (rl_op(&s->m, id) != OpConstant || !rl_i32(&s->m, rl_w(&s->m, id, 1))) return 0;
    *v = rl_w(&s->m, id, 3); return 1;
}
static uint32_t ro_strip(const ro_t *s, uint32_t id) {   // the value behind copies, bit casts and a local variable stored earlier in the same block
    for (int n = 0; n < RO_Deep; n++) {
        uint32_t op = rl_op(&s->m, id);
        if (op == OpBitcast || op == OpCopyObject) { id = rl_w(&s->m, id, 3); continue; }
        uint32_t p = op == OpLoad ? rl_w(&s->m, id, 3) : 0, from = 0;
        if (!p || rl_op(&s->m, p) != OpVariable || rl_w(&s->m, p, 3) != KD_SCFunction) return id;
        for (size_t i = s->prev[s->m.at[id]]; i; i = s->prev[i]) {
            const uint32_t *x = s->m.w + i; uint32_t o = x[0] & 0xffff;
            if (o == OpLabel || o == OpFunctionCall) break;
            if (o == OpStore && x[1] == p) { from = x[2]; break; }
        }
        if (!from) return id;
        id = from;
    }
    return id;
}
static int ro_half(const ro_t *s, uint32_t id, uint32_t op, uint32_t mask, uint32_t *x) {   // 1: x op mask, x in *x; 2: a constant; 0: neither
    uint32_t v; id = ro_strip(s, id);
    if (ro_const(s, id, &v)) return op != PF_BitwiseAnd || v <= mask ? 2 : 0;
    if (rl_op(&s->m, id) != op) return 0;
    uint32_t a = rl_w(&s->m, id, 3), b = rl_w(&s->m, id, 4);
    if (ro_const(s, b, &v) && v == mask) { *x = a; return 1; }
    if (op == PF_BitwiseAnd && ro_const(s, a, &v) && v == mask) { *x = b; return 1; }
    return 0;
}
// How a fetch at this coordinate is read: 0 not as a row, 1 at *x, 2 at its two components put together, 3 the same and both are constant
static int ro_coord(const ro_t *s, uint32_t c, uint32_t *x) {
    if ((rl_op(&s->m, c) != OpCompositeConstruct && rl_op(&s->m, c) != 44) || rl_w(&s->m, c, 0) >> 16 != 5) return 0;
    // (44: OpConstantComposite, a pair of constants the compiler folded)
    uint32_t a = 0, b = 0; int lo = ro_half(s, rl_w(&s->m, c, 3), PF_BitwiseAnd, RO_Row, &a), hi = ro_half(s, rl_w(&s->m, c, 4), PF_ShiftRightLogical, RO_Shift, &b);
    if (!lo || !hi) return 0;
    if (lo == 1 && hi == 1 && ro_strip(s, a) == ro_strip(s, b)) { *x = a; return 1; }
    return lo == 2 && hi == 2 ? 3 : 2;
}
static uint32_t ro_texture(const rl_mod *m, uint32_t var) {   // the 2D image type of a texture variable, 0 when it is none
    uint32_t t = rl_pointee(m, rl_w(m, var, 1), SCUniformConstant);
    if (rl_op(m, t) == OpTypeSampledImage) t = rl_w(m, t, 2);
    return rl_op(m, t) == OpTypeImage && rl_w(m, t, 3) == 1 && !rl_w(m, t, 5) && !rl_w(m, t, 6) && rl_w(m, t, 7) == 1 ? t : 0;
}
uint32_t *vka_spv_rows(const uint32_t *w, size_t nw, const uint16_t *only, int nonly, uint16_t *slots, int max, int *nslots, size_t *out_nw) {
    *nslots = 0; *out_nw = 0;
    if (nw < 5 || w[0] != 0x07230203 || !w[3] || w[3] > 0x400000) return NULL;
    int fetch = 0, row = 0;   // most modules end here
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        if (!(w[i] >> 16) || w[i] >> 16 > nw - i) return NULL;
        fetch |= (w[i] & 0xffff) == OpImageFetch; row |= w[i] == RLI(4, OpConstant) && w[i + 3] == RO_Row;
    }
    if (!fetch || !row) return NULL;
    uint32_t bound = w[3], nb = bound, *bind = calloc(bound, 4), *fetches = calloc(bound, 4), *fixed = calloc(bound, 4), *img_of = calloc(bound, 4); uint8_t *set0 = calloc(bound, 1);
    ro_t S = {{w, nw, nw, bound, calloc(bound, 4)}, calloc(bound, 4), calloc(bound, 1), calloc(nw, sizeof(size_t))}, *s = &S; rl_mod *m = &s->m;
    vec_t o = {0}, g = {0}; int ok = 0, n = 0;
    if (!bind || !fetches || !fixed || !img_of || !set0 || !m->at || !s->own || !s->kind || !s->prev) goto out;
    // The definitions, the sets and bindings, the candidate variables
    size_t caps = 0;
    for (size_t i = 5, p = 0; i < nw; p = i, i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16, id = 0;
        s->prev[i] = p;
        if (op == OpFunction && m->first_fn == nw) m->first_fn = i;
        if (op == KD_Capability && !caps) caps = i + len;
        if (op == OpDecorate && len == 4 && x[1] < bound) { if (x[2] == DecBinding) bind[x[1]] = x[3] + 1; else if (x[2] == DecDescriptorSet) set0[x[1]] = x[3] == 0; }
        if ((op >= 19 && op <= 33) || op == OpLabel) id = len > 1 ? x[1] : 0;
        else if ((op >= 41 && op <= 52) || op == OpUndef || op == 12 || op == OpFunction || op == OpFunctionParameter || op == OpVariable || (i > m->first_fn && !no_result(op))) id = len > 2 ? x[2] : 0;
        if (id && id < bound) m->at[id] = (uint32_t)i;
    }
    if (!caps || m->first_fn == nw) goto out;
    for (uint32_t v = 1; v < bound; v++) if (set0[v] && bind[v] && rl_gvar(m, v) == SCUniformConstant && ro_texture(m, v)) {
        int in = !only; for (int k = 0; k < nonly; k++) in |= only[k] + 1u == bind[v];
        if (in) { s->kind[v] = RO_VAR; s->own[v] = v; }
    }
    // Every use of them and of what is loaded from them
    for (size_t i = m->first_fn; i < nw; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16, x0 = 0; int take = 0;
        if (op == 8 || op == 317) continue;   // OpLine, OpNoLine
        uint32_t src = len >= 4 && x[3] < bound ? x[3] : 0, k = src ? s->kind[src] : 0, v = src ? s->own[src] : 0;
        if (op == OpLoad && k == RO_VAR && x[2] < bound) { s->own[x[2]] = v; s->kind[x[2]] = rl_op(m, x[1]) == OpTypeSampledImage ? RO_LOAD : RO_IMAGE; take = 1; }
        else if (op == OpImage && k == RO_LOAD && x[2] < bound) { s->own[x[2]] = v; s->kind[x[2]] = RO_IMAGE; take = 1; }
        else if (op == OpImageFetch && k == RO_IMAGE && (len == 5 || (len == 7 && x[5] == RO_Lod))) {
            int c = ro_coord(s, x[4], &x0);
            if (c) { fetches[v]++; fixed[v] += c == 3; take = 1; }
        }
        for (uint32_t j = 1; j < len; j++) if ((j != 3 || !take) && (j != 2 || no_result(op)) && !pf_lit(op, j) && x[j] < bound && s->kind[x[j]]) s->kind[s->own[x[j]]] = 0;   // (word 2: mostly the result)
    }
    for (uint32_t v = 1; v < bound; v++) {
        if (s->kind[v] != RO_VAR) continue;
        if (!fetches[v] || fetches[v] == fixed[v]) { s->kind[v] = 0; continue; }
        if (n == max) goto out;
        slots[n++] = (uint16_t)(bind[v] - 1);
    }
    if (!n) goto out;
    #define PUT(...) do { const uint32_t a_[] = {__VA_ARGS__}; if (!put_n(&g, a_, sizeof a_ / sizeof *a_)) goto out; } while (0)
    // The new types, the variables under them, the shift: at the end of the declarations, a buffer type the module has already kept as the one
    #define TAKEN(id) ((id) < bound && s->own[id] && s->kind[s->own[id]] == RO_VAR)
    struct { uint32_t st, img, ptr; } ty[3]; int nt = 0; uint32_t c14 = 0;
    for (size_t i = 5; i < m->first_fn && !c14; i += w[i] >> 16) if (w[i] == RLI(4, OpConstant) && w[i + 3] == RO_Shift && rl_i32(m, w[i + 1])) c14 = w[i + 2];
    for (uint32_t v = 1; v < bound; v++) {
        if (s->kind[v] != RO_VAR) continue;
        uint32_t st = rl_w(m, ro_texture(m, v), 2); int t = 0;
        while (t < nt && ty[t].st != st) t++;
        if (t == nt) {
            if (nt == 3) goto out;
            ty[nt].st = st; ty[nt].img = 0;
            for (size_t i = 5; i < m->first_fn; i += w[i] >> 16) if (w[i] == RLI(9, OpTypeImage) && w[i + 2] == st && w[i + 3] == RO_DimBuffer && !w[i + 4] && !w[i + 5] && !w[i + 6] && w[i + 7] == 1 && !w[i + 8]) ty[nt].img = w[i + 1];
            if (!ty[nt].img) { ty[nt].img = nb++; PUT(RLI(9, OpTypeImage), ty[nt].img, st, RO_DimBuffer, 0, 0, 0, 1, 0); }
            ty[nt].ptr = nb++; PUT(RLI(4, OpTypePointer), ty[nt].ptr, SCUniformConstant, ty[nt].img); nt++;
        }
        img_of[v] = ty[t].img; PUT(RLI(4, OpVariable), ty[t].ptr, v, SCUniformConstant);
    }
    int has_cap = 0; for (size_t i = 5; i < m->first_fn; i += w[i] >> 16) has_cap |= w[i] == RLI(2, KD_Capability) && w[i + 1] == RO_SampledBuffer;
    #undef PUT
    #define PUT(...) do { const uint32_t a_[] = {__VA_ARGS__}; if (!put_n(&o, a_, sizeof a_ / sizeof *a_)) goto out; } while (0)
    if (!put_n(&o, w, 5)) goto out;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16, x0 = 0;
        if (i == caps && !has_cap) PUT(RLI(2, KD_Capability), RO_SampledBuffer);
        if (i == m->first_fn && !put_n(&o, g.w, g.n)) goto out;
        if (op == OpVariable && s->kind[x[2]] == RO_VAR) continue;
        if ((op == OpName || op == OpDecorate) && TAKEN(x[1]) && rl_op(m, x[1]) == OpImage) continue;   // (gone below)
        if (i > m->first_fn && op == OpLoad && TAKEN(x[2])) { PUT(x[0], img_of[s->own[x[2]]]); if (!put_n(&o, x + 2, len - 2)) goto out; continue; }
        if (i > m->first_fn && op == OpImage && TAKEN(x[2])) continue;   // a texel buffer has no sampler: its fetches read the load
        if (i > m->first_fn && op == OpImageFetch && TAKEN(x[3])) {
            uint32_t img = rl_op(m, x[3]) == OpImage ? rl_w(m, x[3], 3) : x[3], at = x0;
            if (ro_coord(s, x[4], &at) != 1) {
                uint32_t lo = rl_w(m, x[4], 3), hi = rl_w(m, x[4], 4), t = rl_w(m, lo, 1), sh = nb++;
                if (!c14 || !rl_i32(m, t)) goto out;   // (a row's shift by 14 is in the module, unless every high half is a constant)
                at = nb++; PUT(RLI(5, PF_ShiftLeftLogical), t, sh, hi, c14, RLI(5, 197), t, at, lo, sh);   // OpBitwiseOr
            }
            PUT(RLI(5, OpImageFetch), x[1], x[2], img, at); continue;
        }
        if (!put_n(&o, x, len)) goto out;
    }
    o.w[3] = nb; ok = 1;
    #undef PUT
    #undef TAKEN
out:
    free(bind); free(fetches); free(fixed); free(img_of); free(set0); free(m->at); free(s->own); free(s->kind); free(s->prev); free(g.w);
    if (!ok) { free(o.w); *nslots = 0; return NULL; }
    *nslots = n; *out_nw = o.n; return o.w;
}
