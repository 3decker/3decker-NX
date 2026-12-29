// vka_spv_narrow: the game's 16- and 8-bit buffer writes as the chip's own (included by vka_spvpatch.c; DM_VK_NARROW).
// The translator only has 32-bit buffer words, so it writes a half word or byte through a helper function: read the word with an atomic, put the bits in, swap it back with a
// compare-exchange, again until no other lane was faster. Two trips to memory at least, more where lanes write neighbours. Here the helper's body becomes one store through a second
// view of the same buffer (same set and binding, both Aliased) made of 16- or 8-bit elements. Byte masks keep the neighbours, as the loop did.
// Only a helper of exactly that form is touched: void f(address, value), one buffer, one atomic read, one exchange, one bit field insert of 16 or 8 bits at (address & 3) * 8,
// word address >> 2, nothing else with an effect. The game's own unaligned half words cannot occur: its hardware faults on them.
enum { NA_Capability = 17, NA_AtomicIAdd = 234, NA_INotEqual = 171 };
typedef struct { const uint32_t *w; uint32_t bound, *at; } na_t;
static uint32_t na_op(const na_t *s, uint32_t id) { return id < s->bound && s->at[id] ? s->w[s->at[id]] & 0xffff : 0; }
static uint32_t na_w(const na_t *s, uint32_t id, int k) { return s->w[s->at[id] + (uint32_t)k]; }
static uint32_t na_bits(const na_t *s, uint32_t id) { while (na_op(s, id) == OpBitcast) id = na_w(s, id, 3); return id; }
static int na_const(const na_t *s, uint32_t id, uint32_t v) { return na_op(s, id) == OpConstant && s->w[s->at[id]] >> 16 == 4 && na_w(s, id, 3) == v; }
static int na_bin(const na_t *s, uint32_t *id, uint32_t op, uint32_t v) {   // *id = x op v: *id becomes x
    uint32_t r = na_bits(s, *id); if (na_op(s, r) != op || !na_const(s, na_bits(s, na_w(s, r, 4)), v)) return 0;
    *id = na_bits(s, na_w(s, r, 3)); return 1;
}
static uint32_t na_chain(const na_t *s, uint32_t id, uint32_t addr) {   // &buffer.words[addr >> 2]: the buffer variable
    if (na_op(s, id) != OpAccessChain && na_op(s, id) != OpInBoundsAccessChain) return 0;
    if (s->w[s->at[id]] >> 16 != 6 || !na_const(s, na_w(s, id, 4), 0) || na_op(s, na_w(s, id, 3)) != OpVariable) return 0;
    uint32_t x = na_w(s, id, 5); return na_bin(s, &x, 194, 2) && x == addr ? na_w(s, id, 3) : 0;
}
// the helper that starts at word i: its element size (16, 8) or 0; *var the buffer, *addr / *val its parameters, *end the word after OpFunctionEnd
static int na_helper(const na_t *s, size_t nw, size_t i, uint32_t *var, uint32_t *addr, uint32_t *val, size_t *body, size_t *end) {
    const uint32_t *w = s->w; uint32_t par[2] = {0}, local = 0, rd = 0, xc = 0, ins = 0, ne = 0; int np = 0, loops = 0, stores = 0, ok = 1; size_t j = i;
    *body = 0;
    for (; j < nw; j += w[j] >> 16) {
        const uint32_t *x = w + j;
        switch (x[0] & 0xffff) {
        case OpFunction: break;
        case OpFunctionParameter: if (np < 2) par[np] = x[2]; np++; break;
        case OpLabel: if (!*body) *body = j + 2; break;
        case OpVariable: ok &= !local && x[0] >> 16 == 4; local = x[2]; break;
        case NA_AtomicIAdd: ok &= !rd && na_const(s, na_bits(s, x[6]), 0); rd = x[2]; break;
        case 230: ok &= !xc; xc = x[2]; break;                      // OpAtomicCompareExchange
        case 201: ok &= !ins; ins = x[2]; break;                    // OpBitFieldInsert
        case NA_INotEqual: ok &= !ne; ne = x[2]; break;
        case OpStore: ok &= x[1] == local && (na_bits(s, x[2]) == rd || na_bits(s, x[2]) == xc); stores++; break;
        case OpLoad: ok &= x[3] == local; break;
        case OpLoopMerge: loops++; break;
        case 250: ok &= x[1] == ne; break;                          // OpBranchConditional: again while the word was another one
        case OpAccessChain: case OpInBoundsAccessChain: case OpBitcast: case 194: case 196: case 199: case OpBranch: case OpReturn: case 0: case 8: case 317: break;
        case OpFunctionEnd: j += w[j] >> 16; goto end;
        default: ok = 0;
        }
    }
    return 0;
end:
    *end = j;
    if (!ok || np != 2 || !local || !rd || !xc || !ins || !ne || loops != 1 || stores != 2) return 0;
    uint32_t v = na_chain(s, na_w(s, rd, 3), par[0]), old = na_bits(s, na_w(s, xc, 8)), sh = na_w(s, ins, 5), a = na_bits(s, na_w(s, ne, 3)), b = na_bits(s, na_w(s, ne, 4));
    if (!v || na_chain(s, na_w(s, xc, 3), par[0]) != v || na_bits(s, na_w(s, xc, 7)) != ins || na_op(s, old) != OpLoad || na_bits(s, na_w(s, ins, 3)) != old || na_bits(s, na_w(s, ins, 4)) != par[1]) return 0;
    if (!((a == xc && b == old) || (a == old && b == xc)) || !na_bin(s, &sh, 196, 3) || !na_bin(s, &sh, 199, 3) || sh != par[0]) return 0;
    *var = v; *addr = par[0]; *val = par[1];
    return na_const(s, na_w(s, ins, 6), 16) ? 16 : na_const(s, na_w(s, ins, 6), 8) ? 8 : 0;
}
uint32_t *vka_spv_narrow(const uint32_t *w, size_t nw, int sizes, size_t *out_nw, int *sites) {   // sizes: 16 | 8, what the device can store
    enum { NH = 32 };
    struct { size_t body, end; uint32_t var, addr, val, view, ptr, elem; int bits; } h[NH]; int nh = 0;
    *out_nw = 0; *sites = 0; if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    na_t S = {.w = w, .bound = w[3]}, *s = &S; vec_t o = {0}; uint32_t nb = w[3], u32 = 0, tvoid = 0, elem[2] = {0}; int bad = 0, need[2] = {0}, cap[2] = {0}, ext[2] = {0}, done = 0; size_t first = nw, deco = 0, iface = 0;
    int cas = 0; for (size_t i = 5; i < nw; i += w[i] >> 16) { if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL; cas |= (w[i] & 0xffff) == 230; }
    if (!cas) return NULL;   // (nearly every module)
    if (!(s->at = calloc(s->bound + 1, 4))) return NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, r = 0;
        if (op == OpFunction && first == nw) first = i;
        if (op == OpDecorate && !deco) deco = i;
        if (op == OpEntryPoint) iface = i;
        if (op == NA_Capability) { cap[0] |= w[i + 1] == 4433; cap[1] |= w[i + 1] == 4448; }
        if (op == 10) { ext[0] |= !strcmp((const char *)(w + i + 1), "SPV_KHR_16bit_storage"); ext[1] |= !strcmp((const char *)(w + i + 1), "SPV_KHR_8bit_storage"); }
        if (op >= OpTypeVoid && op <= OpTypeForwardPointer && len >= 2) r = w[i + 1];
        else if (op != OpLabel && !no_result(op) && len >= 3) r = w[i + 2];
        if (r && r < s->bound) s->at[r] = (uint32_t)i;
        if (op == OpTypeVoid) tvoid = w[i + 1];
        if (op == OpTypeInt && w[i + 2] == 32 && !w[i + 3]) u32 = w[i + 1];
        if (op == OpTypeInt && !w[i + 3] && (w[i + 2] == 16 || w[i + 2] == 8)) elem[w[i + 2] == 8] = w[i + 1];
    }
    if (!u32 || !deco || !iface) goto out;
    for (size_t i = first; i < nw && nh < NH;) {
        if ((w[i] & 0xffff) != OpFunction) { i += w[i] >> 16; continue; }
        size_t e = 0; h[nh].bits = w[i + 1] == tvoid ? na_helper(s, nw, i, &h[nh].var, &h[nh].addr, &h[nh].val, &h[nh].body, &e) : 0; h[nh].end = e;
        if (h[nh].bits & sizes) need[h[nh].bits == 8] = 1, nh++;
        i += w[i] >> 16; if (e) i = e;
    }
    for (int k = 0; k < nh; k++) {   // the buffer is a struct of one array of words, and has a place of its own
        uint32_t pt = na_w(s, h[k].var, 1), st = na_op(s, pt) == OpTypePointer ? na_w(s, pt, 3) : 0, ar = na_op(s, st) == OpTypeStruct && na_w(s, st, 0) >> 16 == 3 ? na_w(s, st, 2) : 0;
        if (na_op(s, ar) != OpTypeRuntimeArray || na_w(s, ar, 2) != u32 || s->w[s->at[h[k].var]] >> 16 != 4) goto out;
    }
    if (!nh) goto out;
#define NE(...) do { const uint32_t x_[] = {__VA_ARGS__}; bad |= !put_n(&o, x_, sizeof x_ / 4); } while (0)
    uint32_t one = 0, zero = nb++; int late = (w[1] >> 8) >= 0x104;   // from SPIR-V 1.4 on the entry point names every global
    for (int k = 0; k < nh; k++) { h[k].view = 0; for (int p = 0; p < k; p++) if (h[p].var == h[k].var && h[p].bits == h[k].bits) h[k].view = h[p].view, h[k].ptr = h[p].ptr; if (!h[k].view) h[k].view = nb++, h[k].ptr = 0; }
    for (int q = 0; q < 2; q++) if (need[q] && !elem[q]) elem[q] = nb++, need[q] = 2;   // 2: the type is new too
    if (need[0]) one = nb++;
    bad |= !put_n(&o, w, 5);
    for (size_t i = 5; i < nw && !bad; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16;
        if (i == 5) { if (need[0] && !cap[0]) NE(2u << 16 | NA_Capability, 4433); if (need[1] && !cap[1]) NE(2u << 16 | NA_Capability, 4448); }   // StorageBuffer16BitAccess, StorageBuffer8BitAccess
        if (op != NA_Capability && !done) {   // the extensions, right behind the capabilities
            done = 1; uint32_t e16[7] = {7u << 16 | 10}, e8[7] = {7u << 16 | 10}; memcpy(e16 + 1, "SPV_KHR_16bit_storage", 22); memcpy(e8 + 1, "SPV_KHR_8bit_storage", 21);
            if (need[0] && !ext[0]) bad |= !put_n(&o, e16, 7);
            if (need[1] && !ext[1]) bad |= !put_n(&o, e8, 7);
        }
        if (i == iface && late) {
            uint32_t extra = 0; for (int k = 0; k < nh; k++) { int again = 0; for (int p = 0; p < k; p++) again |= h[p].view == h[k].view; extra += !again; }
            NE((len + extra) << 16 | OpEntryPoint); bad |= !put_n(&o, x + 1, len - 1);
            for (int k = 0; k < nh; k++) { int again = 0; for (int p = 0; p < k; p++) again |= h[p].view == h[k].view; if (!again) NE(h[k].view); }
            continue;
        }
        if (i == deco) for (int k = 0; k < nh; k++) {   // the views' decorations: the buffer's own, and Aliased on both
            int seen = 0, again = 0; for (int p = 0; p < k; p++) seen |= h[p].view == h[k].view, again |= h[p].var == h[k].var;
            if (seen) continue;
            for (size_t j = deco; j < first; j += w[j] >> 16) if ((w[j] & 0xffff) == OpDecorate && w[j + 1] == h[k].var && w[j + 2] != 20 && w[j + 2] != 19) { NE(w[j], h[k].view); bad |= !put_n(&o, w + j + 2, (w[j] >> 16) - 2); }
            NE(3u << 16 | OpDecorate, h[k].view, 20); if (!again) NE(3u << 16 | OpDecorate, h[k].var, 20);
            uint32_t arr = nb; nb += 2; h[k].ptr = nb++; h[k].elem = arr;   // the array, its struct, the pointer to an element, the pointer to the struct: arr to arr + 3
            nb++;
            NE(4u << 16 | OpDecorate, arr, 6, (uint32_t)h[k].bits / 8);   // ArrayStride
            uint32_t st = na_w(s, na_w(s, h[k].var, 1), 3);
            for (size_t j = deco; j < first; j += w[j] >> 16) if ((w[j] & 0xffff) == OpDecorate && w[j + 1] == st) { NE(w[j], arr + 1); bad |= !put_n(&o, w + j + 2, (w[j] >> 16) - 2); }
            NE(5u << 16 | 72, arr + 1, 0, 35, 0);   // OpMemberDecorate: Offset 0
            for (int p = k + 1; p < nh; p++) if (h[p].view == h[k].view) h[p].ptr = h[k].ptr, h[p].elem = 0;
        }
        if (op == OpDecorate && len == 3 && (x[2] == 20 || x[2] == 19)) { int k = 0; while (k < nh && h[k].var != x[1]) k++; if (k < nh) continue; }   // Aliased is there already; Restrict would be wrong now
        if (i == first) {
            for (int q = 0; q < 2; q++) if (need[q] == 2) NE(4u << 16 | OpTypeInt, elem[q], q ? 8u : 16u, 0);
            NE(4u << 16 | OpConstant, u32, zero, 0); if (need[0]) NE(4u << 16 | OpConstant, u32, one, 1);
            for (int k = 0; k < nh; k++) {
                int seen = 0; for (int p = 0; p < k; p++) seen |= h[p].view == h[k].view;
                if (seen) continue;
                uint32_t arr = h[k].elem, sc = na_w(s, na_w(s, h[k].var, 1), 2), el = elem[h[k].bits == 8];
                NE(3u << 16 | OpTypeRuntimeArray, arr, el); NE(3u << 16 | OpTypeStruct, arr + 1, arr); NE(4u << 16 | OpTypePointer, arr + 2, sc, el); NE(4u << 16 | OpTypePointer, arr + 3, sc, arr + 1);
                NE(4u << 16 | OpVariable, arr + 3, h[k].view, sc);
            }
        }
        int k = 0; while (k < nh && h[k].body != i) k++;
        if (k < nh) {   // the helper's body: one store
            uint32_t a = nb++, c, p, v = nb++, vu = nb++; NE(4u << 16 | OpBitcast, u32, a, h[k].addr);
            if (h[k].bits == 16) { c = nb++; NE(5u << 16 | 194, u32, c, a, one); a = c; }   // OpShiftRightLogical
            p = nb++; NE(4u << 16 | OpBitcast, u32, vu, h[k].val); NE(4u << 16 | 113, elem[h[k].bits == 8], v, vu);   // OpUConvert
            NE(6u << 16 | OpAccessChain, h[k].ptr, p, h[k].view, zero, a); NE(3u << 16 | OpStore, p, v); NE(1u << 16 | OpReturn); NE(1u << 16 | OpFunctionEnd);
            i = h[k].end; if (i >= nw) break;
            x = w + i;
            if (!put_n(&o, x, x[0] >> 16)) bad = 1;   // the next function's OpFunction
            continue;
        }
        bad |= !put_n(&o, x, len);
    }
#undef NE
    if (!bad) { o.w[3] = nb; *out_nw = o.n; *sites = nh; }
out:
    free(s->at); if (!*out_nw) { free(o.w); return NULL; } return o.w;
}
