// vka_spv_widecb (part of vka_spvpatch.c, after vka_spv_wordidx, whose sums it uses): words of a constant buffer read through its 64-bit handle, four at a time.
//
// The library reads such a buffer with one function a word (vk_android_spv.py _buffer_fns, read): R(hosts, ends, off) = off < ends.y ? the word at (off < ends.x ? hosts.xy :
// hosts.zw) + off : 0. A material reads 50 to 100 neighbouring words that way, each with its own checks, carry and fetch, and Turnip can't join them: it can't see through the
// checks that the addresses are neighbours. Here the calls of a block whose offsets are one 16-byte aligned value plus constants, two or more in one 16-byte window, become one
// call of Q(hosts, ends, window), the same function with a load of four words, and each takes its word from it. No branch is added.
//
// Why the words are the same: a buffer starts at a multiple of 16 (its handle holds the address >> 4), its size is one (size >> 4 there), and the ends of the pool table's entries
// are multiples of the page size, so ends.x and ends.y are multiples of 16 (or ends.x is ~0: the entry ends 4 GiB on). So all four words of a window lie on one side of both,
// and R's answer for the window's start holds for each of them. For the same reason Q never reads past what R may read, and its address is a multiple of 16. (Outside the
// buffer Q reads the 16 bytes at its start, or the table's sink, and gives 0.) A constant buffer does not change within a draw or dispatch, so a read may stand earlier.
// R is taken only when the value it returns is, operation for operation, the one above; only offsets with 4 low bits known to be 0 are joined.
enum { WB_MAX = 4096, WB_TERMS = 6 };
typedef struct { size_t i; uint32_t p, l, t[WB_TERMS], c, q; int8_t neg[WB_TERMS]; int n, k, lead; } wb_call;   // the call at word i: hosts, ends, the offset's terms and constant; q: the id of its window's words, lead: this call makes it
typedef struct { const wi_t *s; const uint32_t *p; char b[2048]; size_t n; } wb_str;
static void wb_put(wb_str *o, const char *t) { size_t k = strlen(t); if (o->n + k < sizeof o->b) memcpy(o->b + o->n, t, k + 1); o->n += k; }
static void wb_expr(wb_str *o, uint32_t id, int depth) {   // the value id as text: h, e, o the parameters, casts left out; anything not known here as !
    static const struct { uint32_t op, n; const char *t; } K[] = {{RL_ULessThan, 2, "<"}, {OpSelect, 3, "?"}, {OpIAdd, 2, "+"}, {OpCompositeConstruct, 2, "#"}, {OpConvertUToPtr, 1, "@"}, {OpLoad, 1, "*"}};
    const wi_t *s = o->s; id = wi_bits(s, id); uint32_t op = wi_op(s, id), v; char t[16];
    if (o->n >= sizeof o->b || depth > 24) { o->n = sizeof o->b; return; }
    for (int k = 0; k < 3; k++) if (id == o->p[k]) { wb_put(o, k == 0 ? "h" : k == 1 ? "e" : "o"); return; }
    if (wi_const(s, id, &v)) { snprintf(t, sizeof t, "%u", v); wb_put(o, t); return; }
    if (op == RL_CompositeExtract && wi_w(s, id, 0) >> 16 == 5) { wb_expr(o, wi_w(s, id, 3), depth + 1); snprintf(t, sizeof t, "%u", wi_w(s, id, 4)); wb_put(o, t); return; }
    for (size_t k = 0; k < sizeof K / sizeof *K; k++) if (op == K[k].op) {
        if (op == OpLoad ? wi_w(s, id, 0) >> 16 != 6 || wi_w(s, id, 4) != 2 : wi_w(s, id, 0) >> 16 != 3 + K[k].n) break;   // (a load: Aligned and nothing else)
        wb_put(o, K[k].t); wb_put(o, "("); for (uint32_t a = 0; a < K[k].n; a++) { if (a) wb_put(o, ","); wb_expr(o, wi_w(s, id, 3 + (int)a), depth + 1); }
        wb_put(o, ")"); return;
    }
    wb_put(o, "!");
}
#define WB_OK "<(o,e1)"
#define WB_O "?(" WB_OK ",o,0)"
#define WB_F "<(" WB_O ",e0)"
#define WB_L "?(" WB_F ",h0,h2)"
#define WB_LO "+(" WB_L "," WB_O ")"
#define WB_READ "?(" WB_OK ",*(@(#(" WB_LO ",+(+(?(" WB_F ",h1,h3),0),?(<(" WB_LO "," WB_L "),1,0))))),0)"
static int wb_low(const wi_t *s, uint32_t id, int depth) {   // how many low bits of a word are known to be 0
    uint32_t v; id = wi_bits(s, id); if (wi_const(s, id, &v)) return v ? __builtin_ctz(v) : 32;
    if (depth > 16 || !wi_op(s, id) || !wi_word(s, wi_w(s, id, 1))) return 0;
#define WB_K(k) wb_low(s, wi_w(s, id, k), depth + 1)
    int a, b; switch (wi_op(s, id)) {
    case OpIAdd: case 130: case 197: a = WB_K(3); b = WB_K(4); return a < b ? a : b;   // (OpISub, OpBitwiseOr)
    case OpSelect: a = WB_K(4); b = WB_K(5); return a < b ? a : b;
    case RL_BitwiseAnd: a = WB_K(3); b = WB_K(4); return a > b ? a : b;
    case RL_IMul: a = WB_K(3) + WB_K(4); return a > 32 ? 32 : a;
    case 196: if (!wi_const(s, wi_bits(s, wi_w(s, id, 4)), &v) || v > 31) return 0; a = WB_K(3) + (int)v; return a > 32 ? 32 : a;   // OpShiftLeftLogical
    default: return 0; }
#undef WB_K
}
uint32_t *vka_spv_widecb(const uint32_t *w, size_t nw, size_t *out_nw, int *reads, int *calls) {
    *out_nw = 0; *reads = *calls = 0; if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    wi_t S = {.w = w, .bound = w[3]}, *s = &S; vec_t d = {0}, f = {0}, b = {0}, o = {0}; uint32_t nb = w[3], R = 0, u32 = 0, pv4 = 0, prm[3] = {0}, k4[4] = {0}, Q = 0; size_t first = nw, ra = 0, re = 0; int bad = 0, nc = 0, from = 0, ptr = 0;
    wb_call *c = NULL; wb_str *x = NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) { if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL; ptr |= (w[i] & 0xffff) == OpConvertUToPtr; }
    if (!ptr || !(s->at = calloc(s->bound + 1, 4)) || !(c = malloc(WB_MAX * sizeof *c)) || !(x = malloc(sizeof *x))) goto out;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, r = 0; if (op == OpFunction && first == nw) first = i;
        if (i < first) { if (op >= OpTypeVoid && op <= OpTypeForwardPointer && len >= 2) r = w[i + 1]; else if (((op >= OpConstantTrue && op <= OpSpecConstantOp) || op == OpVariable) && len >= 3) r = w[i + 2]; }
        else if (op != OpLabel && !no_result(op) && len >= 3) r = w[i + 2];
        if (r && r < s->bound) s->at[r] = (uint32_t)i;
    }
    uint32_t np = 0;
    for (size_t i = first, a = 0; i < nw && !R; i += w[i] >> 16) {   // R: one block that returns WB_READ of (uvec4, uvec2, uint)
        uint32_t op = w[i] & 0xffff; if (op == OpFunction) a = i, np = 0;
        if (op == OpFunctionParameter) { if (np < 3) prm[np] = w[i + 2]; np++; }
        if (op != OpReturnValue || np != 3 || !a || i - a > 400) continue;
        uint32_t tv = wi_w(s, prm[0], 1), tl = wi_w(s, prm[1], 1), t = wi_w(s, prm[2], 1), nl = 0;
        if (w[a + 1] != t || !wi_word(s, t) || wi_w(s, t, 3) || wi_op(s, tv) != OpTypeVector || wi_w(s, tv, 2) != t || wi_w(s, tv, 3) != 4 || wi_op(s, tl) != OpTypeVector || wi_w(s, tl, 2) != t || wi_w(s, tl, 3) != 2) continue;
        for (size_t j = a; j < i; j += w[j] >> 16) nl += (w[j] & 0xffff) == OpLabel; if (nl != 1) continue;
        *x = (wb_str){.s = s, .p = prm}; wb_expr(x, w[i + 1], 0); if (strcmp(x->b, WB_READ)) continue;
        R = w[a + 2]; ra = a; re = i; u32 = t;
    }
    if (!R) goto out;
    uint32_t v4 = wi_w(s, prm[0], 1);
    for (size_t i = first; i < nw; i += w[i] >> 16) {   // the calls, block by block
        uint32_t op = w[i] & 0xffff; if (op == OpLabel) from = nc;
        if (op != OpFunctionCall || w[i] >> 16 != 7 || w[i + 3] != R || (i > ra && i < re)) continue;
        if (nc == WB_MAX) break;
        s->n = 0; s->c = 0; wb_call *k = c + nc; if (!wi_sum(s, w[i + 6], 0, 0) || s->n > WB_TERMS) continue;
        *k = (wb_call){.i = i, .p = w[i + 4], .l = w[i + 5], .c = s->c, .n = s->n}; int low = 32;
        for (int q = 0; q < s->n; q++) { int z = wb_low(s, s->t[q], 0); if (z < low) low = z; k->t[q] = s->t[q]; k->neg[q] = s->neg[q]; }
        if (low < 4 || k->c & 3) continue;
        k->k = (int)(k->c >> 2 & 3); nc++;
        for (int q = nc - 2; q >= from; q--) if (c[q].p == k->p && c[q].l == k->l && c[q].c >> 4 == k->c >> 4 && c[q].n == k->n && !memcmp(c[q].t, k->t, (size_t)k->n * 4) && !memcmp(c[q].neg, k->neg, (size_t)k->n)) {
            if (!c[q].q) { c[q].q = nb++; c[q].lead = 1; ++*reads; ++*calls; }
            k->q = c[q].q; ++*calls; break;
        }
    }
    if (!*reads) goto out;
#define WD(v, ...) do { const uint32_t x_[] = {__VA_ARGS__}; bad |= !put_n(&v, x_, sizeof x_ / 4); } while (0)
    for (size_t i = 5; i < first; i += w[i] >> 16) if ((w[i] & 0xffff) == OpTypePointer && w[i + 2] == SCPhysicalStorageBuffer && w[i + 3] == v4) pv4 = w[i + 1];
    if (!pv4) { pv4 = nb++; WD(d, 4u << 16 | OpTypePointer, pv4, SCPhysicalStorageBuffer, v4); }
    for (uint32_t k = 0; k < 4; k++) { k4[k] = nb++; WD(d, 4u << 16 | OpConstant, u32, k4[k], k * 4); }
    // Q: R again, its load one of four words, the choice of 0 made word by word
    Q = nb++; uint32_t base = nb, sel = wi_bits(s, w[re + 1]), ld = wi_bits(s, wi_w(s, sel, 4)), adr = wi_bits(s, wi_w(s, ld, 3)), ft = nb + s->bound, r4[4]; nb = ft + 1;
#define WQ(id) ((id) < s->bound && s->at[id] > ra && s->at[id] < re ? base + (id) : (id))
    WD(d, 6u << 16 | 33u, ft, v4, wi_w(s, prm[0], 1), wi_w(s, prm[1], 1), u32);   // OpTypeFunction
    WD(f, 5u << 16 | OpFunction, v4, Q, 0, ft);
    for (size_t i = ra + (w[ra] >> 16); i < re && !bad; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, y[8]; if (len > 8) { bad = 1; break; }
        if (op == OpLabel) { WD(f, w[i], base + w[i + 1]); continue; }
        if (s->at[ld] < i) break;   // (after the load: only its choice)
        memcpy(y, w + i, len * 4); y[2] = base + y[2];
        for (uint32_t k = 3; k < len && op != OpFunctionParameter; k++) if ((op != RL_CompositeExtract && op != OpLoad) || k == 3) y[k] = WQ(y[k]);   // (a load of its own, such as the lane word of vka_memu_pair.inc: as it is)
        if (y[2] == base + adr) y[1] = pv4;
        if (y[2] == base + ld) { y[1] = v4; y[3] = base + adr; y[5] = 16; }
        bad |= !put_n(&f, y, len);
    }
    for (uint32_t k = 0, e; k < 4; k++) { e = nb++; r4[k] = nb++; WD(f, 5u << 16 | RL_CompositeExtract, u32, e, base + ld, k); WD(f, 6u << 16 | OpSelect, u32, r4[k], WQ(wi_w(s, sel, 3)), e, wi_w(s, sel, 5)); }
    uint32_t r = nb++; WD(f, 7u << 16 | OpCompositeConstruct, v4, r, r4[0], r4[1], r4[2], r4[3]); WD(f, 2u << 16 | OpReturnValue, r); WD(f, 1u << 16 | OpFunctionEnd);
    size_t at = first; for (int k = 0; k < nc && !bad; k++) {
        if (!c[k].q) continue;
        size_t i = c[k].i; bad |= !put_n(&b, w + at, i - at); at = i + 7;
        if (c[k].lead) {
            uint32_t off = w[i + 6]; if (wi_w(s, off, 1) != u32) { r = nb++; WD(b, 4u << 16 | OpBitcast, u32, r, off); off = r; }
            if (c[k].k) { r = nb++; WD(b, 5u << 16 | 130u, u32, r, off, k4[c[k].k]); off = r; }   // OpISub: back to the window's start
            WD(b, 7u << 16 | OpFunctionCall, v4, c[k].q, Q, c[k].p, c[k].l, off);
        }
        WD(b, 5u << 16 | RL_CompositeExtract, w[i + 1], w[i + 2], c[k].q, (uint32_t)c[k].k);
    }
    bad |= !put_n(&b, w + at, nw - at) || nb > (1u << 23);
    if (!bad && put_n(&o, w, first) && put_n(&o, d.w, d.n) && put_n(&o, f.w, f.n) && put_n(&o, b.w, b.n)) { o.w[3] = nb; *out_nw = o.n; } else { free(o.w); o.w = NULL; }
#undef WQ
#undef WD
out:
    if (!o.w) *reads = *calls = 0;
    free(s->at); free(c); free(x); free(d.w); free(f.w); free(b.w); return o.w;
}
