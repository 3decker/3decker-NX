// vka_spv_wordidx (part of vka_spvpatch.c): neighbouring words of a storage buffer read by indices the driver sees are neighbours.
//
// The translator reads a storage buffer as an array of 32-bit words, and the word of byte T + 4k as index (T + 4k) >> 2, T being the game's offset and the buffer's own.
// Turnip puts reads of up to four words next to each other into one fetch, but only when their indices are one value plus constants, and it does not take a constant out of
// a shift. So each word of a structure was a fetch of its own. Here the index becomes (T >> 2) + k, T >> 2 keeping the sign, T the sum's other terms in one order.
//
// Why it is the same word: with T and 4k as signed numbers, (T >> 2) + k (an arithmetic shift) is (T + 4k) >> 2 exactly, and when the 32-bit sum lies inside a buffer (below
// 2^31) the signed sum is that number too, as |4k| < 2^29. A sum outside a buffer stays outside (an index of 2^29 or more). The logical shift is wrong: a T below zero
// that 4k brings back (x - 16 + 32) gives an index 2^30 too high, and Turnip does not drop those bits (ir3_nir_try_propagate_bit_shift): the read gave 0 (Dev 787).
// Turnip alone, as others gain nothing from it. Only arrays of 4-byte words in a storage buffer; function, workgroup and uniform arrays are left alone.
enum { WI_TERMS = 24, WI_NC = 4096 };
typedef struct { const uint32_t *w; uint32_t bound, *at, t[WI_TERMS]; int8_t neg[WI_TERMS]; int n; uint32_t c; } wi_t;
static uint32_t wi_op(const wi_t *s, uint32_t id) { return id < s->bound && s->at[id] ? s->w[s->at[id]] & 0xffff : 0; }
static uint32_t wi_w(const wi_t *s, uint32_t id, int k) { return s->w[s->at[id] + (uint32_t)k]; }
static uint32_t wi_bits(const wi_t *s, uint32_t id) { while (wi_op(s, id) == OpBitcast) id = wi_w(s, id, 3); return id; }
static int wi_word(const wi_t *s, uint32_t t) { return wi_op(s, t) == OpTypeInt && wi_w(s, t, 2) == 32; }
static int wi_const(const wi_t *s, uint32_t id, uint32_t *v) { if (wi_op(s, id) != OpConstant || !wi_word(s, wi_w(s, id, 1))) return 0; *v = wi_w(s, id, 3); return 1; }
static int wi_sum(wi_t *s, uint32_t id, int neg, int depth) {   // the terms of a sum of 32-bit words, constants apart; 0: too long
    uint32_t v, r = wi_bits(s, id), op = wi_op(s, r);
    if (wi_const(s, r, &v)) { s->c += neg ? 0u - v : v; return 1; }
    if ((op == OpIAdd || op == 130) && wi_word(s, wi_w(s, r, 1)) && depth < WI_TERMS) return wi_sum(s, wi_w(s, r, 3), neg, depth + 1) && wi_sum(s, wi_w(s, r, 4), op == OpIAdd ? neg : !neg, depth + 1);
    if (s->n == WI_TERMS) return 0;
    int i = s->n++; for (; i && (s->neg[i - 1] > neg || (s->neg[i - 1] == neg && s->t[i - 1] > r)); i--) s->t[i] = s->t[i - 1], s->neg[i] = s->neg[i - 1];   // added ones first, each by id
    s->t[i] = r; s->neg[i] = (int8_t)neg; return 1;
}
uint32_t *vka_spv_wordidx(const uint32_t *w, size_t nw, int mode, size_t *out_nw, int *sites) {   // mode 2: pixel shaders only, 3: the others only
    *out_nw = 0; *sites = 0; if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    wi_t S = {.w = w, .bound = w[3]}, *s = &S; vec_t b = {0}, o = {0}; uint32_t u32 = 0, nb = w[3], cv[WI_NC], cid[WI_NC]; int nc = 0, bad = 0; size_t first = nw; uint8_t *f = NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL;
    if (!(s->at = calloc(s->bound + 1, 4)) || !(f = calloc(s->bound + 1, 1))) goto out;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, r = 0;
        if (op == OpFunction && first == nw) first = i;
        if (op == OpEntryPoint && mode > 1 && (w[i + 1] == 4) != (mode == 2)) goto out;
        if (op == OpDecorate && len == 4 && w[i + 2] == 6 && w[i + 3] == 4 && w[i + 1] < s->bound) f[w[i + 1]] |= 1;   // ArrayStride 4
        if (op == OpDecorate && len == 3 && w[i + 2] == 3 && w[i + 1] < s->bound) f[w[i + 1]] |= 2;   // BufferBlock
        if (i < first) { if (op >= OpTypeVoid && op <= OpTypeForwardPointer && len >= 2) r = w[i + 1]; else if (((op >= OpConstantTrue && op <= OpSpecConstantOp) || op == OpVariable) && len >= 3) r = w[i + 2]; }
        else if (op != OpLabel && !no_result(op) && len >= 3) r = w[i + 2];
        if (r && r < s->bound) { s->at[r] = (uint32_t)i; if (op == OpTypeInt && w[i + 2] == 32 && !w[i + 3]) u32 = r; }
    }
    if (!u32) goto out;
#define WE(...) do { const uint32_t x_[] = {__VA_ARGS__}; bad |= !put_n(&b, x_, sizeof x_ / 4); } while (0)
#define WC(v, id) do { uint32_t v_ = (v); int k_ = 0; while (k_ < nc && cv[k_] != v_) k_++; if (k_ == nc) { if (nc == WI_NC) { bad = 1; break; } cv[nc] = v_; cid[nc++] = nb++; } id = cid[k_]; } while (0)
    for (size_t i = first; i < nw && !bad; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16, two, q;
        if ((op != OpAccessChain && op != OpInBoundsAccessChain) || len != 6 || wi_op(s, x[3]) != OpVariable) goto copy;
        uint32_t pt = wi_w(s, x[3], 1), st = wi_op(s, pt) == OpTypePointer ? wi_w(s, pt, 3) : 0, ar = wi_op(s, st) == OpTypeStruct && wi_w(s, st, 0) >> 16 == 3 ? wi_w(s, st, 2) : 0;   // a struct of one array
        if (wi_op(s, ar) != OpTypeRuntimeArray || !(f[ar] & 1) || !(wi_w(s, pt, 2) == 12 || (wi_w(s, pt, 2) == 2 && (f[st] & 2)))) goto copy;
        q = wi_bits(s, x[5]);
        if (wi_op(s, q) != 194 || !wi_word(s, wi_w(s, q, 1)) || !wi_const(s, wi_w(s, q, 4), &two) || two != 2) goto copy;
        s->n = 0; s->c = 0; if (!wi_sum(s, wi_w(s, q, 3), 0, 0) || !s->n || s->c < 4 || s->c + (1u << 29) >= 1u << 30) goto copy;   // (no whole word, or a constant too far)
        uint32_t acc = 0, c = 0, r;
        for (int k = 0; k < s->n; k++) {
            uint32_t t = s->t[k]; if (wi_w(s, t, 1) != u32) { r = nb++; WE(4u << 16 | OpBitcast, u32, r, t); t = r; }
            if (!acc && !s->neg[k]) { acc = t; continue; }
            if (!acc) WC(0, acc);
            r = nb++; WE(5u << 16 | (s->neg[k] ? 130u : OpIAdd), u32, r, acc, t); acc = r;
        }
        if (s->c & 3) { WC(s->c & 3, c); r = nb++; WE(5u << 16 | OpIAdd, u32, r, acc, c); acc = r; }
        WC(2, c); r = nb++; WE(5u << 16 | 195u, u32, r, acc, c); acc = r;   // OpShiftRightArithmetic
        WC((uint32_t)((int32_t)s->c >> 2), c); r = nb++; WE(5u << 16 | OpIAdd, u32, r, acc, c);
        WE(x[0], x[1], x[2], x[3], x[4], r); ++*sites; continue;
copy:   bad |= !put_n(&b, x, len);
    }
    if (bad || !*sites) goto out;
    bad = !put_n(&o, w, first); for (int k = 0; k < nc; k++) { const uint32_t x_[] = {4u << 16 | OpConstant, u32, cid[k], cv[k]}; bad |= !put_n(&o, x_, 4); }
    bad |= !put_n(&o, b.w, b.n);
    if (bad) { free(o.w); o.w = NULL; } else { o.w[3] = nb; *out_nw = o.n; }
out:
#undef WE
#undef WC
    if (!o.w) *sites = 0;
    free(s->at); free(f); free(b.w); return o.w;
}
