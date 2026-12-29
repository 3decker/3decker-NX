// vka_spv_vp_swizzle: the module's clip position goes out through NVN's viewport swizzle (nvnCommandBufferSetViewportSwizzles), which Vulkan has no state for: each component becomes any of the four,
// negated or not. swz: 3 bits per component x, y, z, w, NVNviewportSwizzle ^ 2 * component (0: as it is). Applied where the position is final: before each return of a vertex or evaluation shader's entry
// function, before each vertex a geometry shader emits. gl_Position as member 0 of an Output block or a variable of its own, a vec4 of 32-bit floats. malloc'd; NULL: not rewritten, err says why
uint32_t *vka_spv_vp_swizzle(const uint32_t *w, size_t nw, uint32_t swz, size_t *out_nw, char *err, size_t errn) {
#define FAIL(...) do { snprintf(err, errn, __VA_ARGS__); goto fail; } while (0)
    enum { ModelVertex = 0, ModelTessEval = 2, ModelGeometry = 3 };
    spvmod_t G; vec_t o = {0}, decl = {0}; uint8_t *pos = NULL; uint32_t ep = 0, model = 0, neps = 0, first_fn = 0; *out_nw = 0; err[0] = 0;
    if (!smod_open(&G, w, nw)) FAIL("not SPIR-V");
    if (!(pos = calloc(G.bound, 1))) FAIL("out of memory");   // 1: a struct whose member 0 is BuiltIn Position; 2: a variable that is
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16; if (!len || i + len > nw) FAIL("bad instruction length");
        if (op == OpFunction) { first_fn = (uint32_t)i; break; }
        if (op == OpEntryPoint && len >= 3) { neps++; model = w[i + 1]; ep = w[i + 2]; }
        if (op == OpMemberDecorateL && len >= 5 && w[i + 2] == 0 && w[i + 3] == DecBuiltIn && w[i + 4] == BIPositionL && w[i + 1] < G.bound) pos[w[i + 1]] = 1;
        if (op == OpDecorate && len >= 4 && w[i + 2] == DecBuiltIn && w[i + 3] == BIPositionL && w[i + 1] < G.bound) pos[w[i + 1]] = 2;
    }
    if (neps != 1 || !first_fn || (model != ModelVertex && model != ModelTessEval && model != ModelGeometry)) FAIL("not one vertex, evaluation or geometry entry point");
    uint32_t var = 0, v4 = 0, direct = 0;
    for (uint32_t v = 1; v < G.bound && !var; v++) {
        if (G.op[v] != OpVariable || G.a2[v] != SCOutput || G.a1[v] >= G.bound) continue;
        uint32_t t = G.a2[G.a1[v]];
        if (t < G.bound && G.op[t] == OpTypeStruct && pos[t] == 1) { var = v; v4 = G.a1[t]; }
        else if (pos[v] == 2) { var = v; v4 = t; direct = 1; }
    }
    if (!var) FAIL("no position is written");
    if (v4 >= G.bound || G.op[v4] != OpTypeVector || G.a2[v4] != 4 || G.op[G.a1[v4]] != OpTypeFloat || G.a1[G.a1[v4]] != 32) FAIL("the position is no vec4 of floats");
    uint32_t nb = G.bound, t_i = 0, ptr = 0, zero = 0, one = nb++, minus = nb++, sign = nb++, c[4];
    for (int k = 0; k < 4; k++) c[k] = (swz >> 3 * k & 7) ^ 2u * k;   // NVNviewportSwizzle: component << 1 | negative
    if (!direct) {
        for (uint32_t t = 1; t < G.bound; t++) {
            if (G.op[t] == OpTypeInt && G.a1[t] == 32 && !t_i) t_i = t;
            if (G.op[t] == OpTypePointer && G.a1[t] == SCOutput && G.a2[t] == v4) ptr = t; }
        if (!t_i) { t_i = nb++; if (!put_n(&decl, (uint32_t[]){4u << 16 | OpTypeInt, t_i, 32, 0}, 4)) FAIL("out of memory"); }
        if (!ptr) { ptr = nb++; if (!put_n(&decl, (uint32_t[]){4u << 16 | OpTypePointer, ptr, SCOutput, v4}, 4)) FAIL("out of memory"); }
        zero = nb++; if (!put_n(&decl, (uint32_t[]){4u << 16 | OpConstant, t_i, zero, 0}, 4)) FAIL("out of memory");
    }
    { uint32_t f = G.a1[v4], x[] = {4u << 16 | OpConstant, f, one, 0x3f800000u, 4u << 16 | OpConstant, f, minus, 0xbf800000u,
        7u << 16 | OpConstantComposite, v4, sign, c[0] & 1 ? minus : one, c[1] & 1 ? minus : one, c[2] & 1 ? minus : one, c[3] & 1 ? minus : one};
      if (!put_n(&decl, x, sizeof x / 4)) FAIL("out of memory"); }
    if (!put_n(&o, w, 5)) FAIL("out of memory");
    int in_ep = 0, sites = 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16; if (!len || i + len > nw) FAIL("bad instruction length");
        if (i == first_fn && !put_n(&o, decl.w, decl.n)) FAIL("out of memory");
        if (op == OpFunction && len >= 3) in_ep = w[i + 2] == ep;
        if (model == ModelGeometry ? op == OpEmitVertexL || op == OpEmitStreamVertexL : in_ep && op == OpReturn) {
            uint32_t at = var, v = nb++, s = nb++, m = nb++;
            if (!direct) { at = nb++; if (!put_n(&o, (uint32_t[]){5u << 16 | OpAccessChain, ptr, at, var, zero}, 5)) FAIL("out of memory"); }
            uint32_t x[] = {4u << 16 | OpLoad, v4, v, at, 9u << 16 | 79 /* OpVectorShuffle */, v4, s, v, v, c[0] >> 1, c[1] >> 1, c[2] >> 1, c[3] >> 1,
                            5u << 16 | 133 /* OpFMul */, v4, m, s, sign, 3u << 16 | OpStore, at, m};
            if (!put_n(&o, x, sizeof x / 4)) FAIL("out of memory"); sites++;
        }
        if (!put_n(&o, w + i, len)) FAIL("out of memory");
    }
    if (!sites) FAIL("nowhere is the position final");
    o.w[3] = nb; smod_close(&G); free(decl.w); free(pos); *out_nw = o.n; return o.w;
fail:
    smod_close(&G); free(decl.w); free(pos); free(o.w); return NULL;
#undef FAIL
}
