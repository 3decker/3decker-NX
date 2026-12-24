// vka_spv_half_bcast: half-subgroup shuffles as two broadcasts (plain C, no Vulkan: unit-tested on the Mac by dm/tools/tests/test_vka_half_bcast.py).
//
// For a guest warp shuffle the translator, on a library built for 64-lane subgroups, reads lane (SubgroupLocalInvocationId & ~31) | k, k a constant under 32: lane k
// of the invocation's own 32-lane half. Turnip has no arbitrary-index shuffle (ir3 makes each OpGroupNonUniformShuffle a loop of rotates, vka_shader.c shuffle_plan), but
// a constant index is a broadcast. So each such shuffle becomes OpGroupNonUniformBroadcast of lane k and of lane 32 + k and an OpSelect on (lane & ~31) != 0: the
// same lane's value wherever the subgroup has exactly 64 lanes (on 128 lanes the upper halves would need two more broadcasts; vka_shader.c applies it only at 64). A source
// lane that is inactive gives an undefined value in both forms. Taken: the index (under OpBitcast) an OpBitwiseOr of such an AND and a constant under 32 in either order,
// or the AND alone (k 0), the AND of an OpLoad of a BuiltIn SubgroupLocalInvocationId variable and the constant 0xffffffe0 in either order, a scalar result (an OpSelect
// with a vector result needs a vector condition before SPIR-V 1.4: those sites are left). Ocarina of Time's grass task / mesh shaders: 1,344 shuffles in 42 modules,
// GPU busy about 1.7 ms (6 %) lower a frame on the Adreno 740 (2026-12-08)
#include "vka_spvpatch.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { OpTypeBool = 20, OpTypeInt = 21, OpTypeFloat = 22, OpConstant = 43, OpFunction = 54, OpLoad = 61, OpDecorate = 71, OpBitcast = 124, OpINotEqual = 171,
       OpSelect = 169, OpBitwiseOr = 197, OpBitwiseAnd = 199, OpCapability = 17, OpGroupNonUniformBroadcast = 337, OpGroupNonUniformShuffle = 345 };
enum { DecBuiltIn = 11, BILane = 41, CapBallot = 64, HALF_MASK = 0xffffffe0u, MAXK = 32, MAXT = 8 };

typedef struct { const uint32_t *w; size_t nw; uint32_t bound; uint32_t *def; uint8_t *lane; } hb_mod;   // def[id]: word offset of the instruction that defines it (0 none)

static const uint32_t *hb_ins(const hb_mod *m, uint32_t id) { return id && id < m->bound && m->def[id] ? m->w + m->def[id] : NULL; }
static uint32_t hb_strip(const hb_mod *m, uint32_t id) {   // through OpBitcast
    for (int n = 0; n < 16; n++) { const uint32_t *x = hb_ins(m, id); if (!x || (x[0] & 0xffff) != OpBitcast) break; id = x[3]; }
    return id;
}
static int hb_const(const hb_mod *m, uint32_t id, uint32_t *v) {
    const uint32_t *x = hb_ins(m, hb_strip(m, id));
    if (!x || (x[0] & 0xffff) != OpConstant || (x[0] >> 16) != 4) return 0;
    *v = x[3]; return 1;
}
static uint32_t hb_lane_and(const hb_mod *m, uint32_t id) {   // the id of (lane & 0xffffffe0) under casts, 0 if id is not one
    const uint32_t *x = hb_ins(m, hb_strip(m, id));
    if (!x || (x[0] & 0xffff) != OpBitwiseAnd || (x[0] >> 16) != 5) return 0;
    for (int s = 0; s < 2; s++) {
        uint32_t c; const uint32_t *l = hb_ins(m, hb_strip(m, x[3 + s]));
        if (hb_const(m, x[4 - s], &c) && c == HALF_MASK && l && (l[0] & 0xffff) == OpLoad && l[3] < m->bound && m->lane[l[3]]) return x[2];
    }
    return 0;
}
static int hb_match(const hb_mod *m, uint32_t idx, uint32_t *and_id, uint32_t *k) {
    if ((*and_id = hb_lane_and(m, idx))) { *k = 0; return 1; }
    const uint32_t *x = hb_ins(m, hb_strip(m, idx));
    if (!x || (x[0] & 0xffff) != OpBitwiseOr || (x[0] >> 16) != 5) return 0;
    for (int s = 0; s < 2; s++) if ((*and_id = hb_lane_and(m, x[3 + s])) && hb_const(m, x[4 - s], k) && *k < MAXK) return 1;
    return 0;
}
static int hb_scalar(const hb_mod *m, uint32_t type) {
    const uint32_t *t = hb_ins(m, type); uint32_t op = t ? t[0] & 0xffff : 0;
    return op == OpTypeInt || op == OpTypeFloat || op == OpTypeBool;
}

typedef struct { uint32_t *w; size_t n, cap; } hb_vec;
static int hb_put(hb_vec *v, const uint32_t *x, size_t n) {
    if (v->n + n > v->cap) { size_t c = v->cap ? v->cap : 4096; while (c < v->n + n) c *= 2; uint32_t *p = realloc(v->w, c * 4); if (!p) return 0; v->w = p; v->cap = c; }
    memcpy(v->w + v->n, x, n * 4); v->n += n; return 1;
}

uint32_t *vka_spv_half_bcast(const uint32_t *w, size_t nw, size_t *out_nw, int *sites, char *err, size_t errn) {
    *sites = 0; if (errn) err[0] = 0;
    if (nw < 5 || w[0] != 0x07230203) { snprintf(err, errn, "not a SPIR-V module"); return NULL; }
    hb_mod m = {w, nw, w[3], calloc(w[3] ? w[3] : 1, sizeof(uint32_t)), calloc(w[3] ? w[3] : 1, 1)};
    uint32_t *o = NULL; hb_vec v = {0};
    if (!m.def || !m.lane) { snprintf(err, errn, "out of memory"); goto done; }
    uint32_t u32 = 0, boolean = 0; int ballot = 0, lanes = 0; size_t cap_end = 0, fn_at = 0;
    for (size_t i = 5; i < nw;) {   // index: definitions, lane variables, the types it reuses, where the capabilities and the declarations end
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16;
        if (!len || i + len > nw) { snprintf(err, errn, "a malformed instruction at word %zu", i); goto done; }
        uint32_t res = op == OpTypeBool || op == OpTypeInt || op == OpTypeFloat ? (len >= 2 ? w[i + 1] : 0)
                     : op == OpConstant || op == OpLoad || op == OpBitcast || op == OpBitwiseAnd || op == OpBitwiseOr ? (len >= 4 ? w[i + 2] : 0) : 0;   // (operand 3 read)
        if (res && res < m.bound) m.def[res] = (uint32_t)i;
        if (op == OpCapability && len == 2 && !fn_at) { cap_end = i + len; if (w[i + 1] == CapBallot) ballot = 1; }
        else if (op == OpDecorate && len == 4 && w[i + 2] == DecBuiltIn && w[i + 3] == BILane && w[i + 1] < m.bound) m.lane[w[i + 1]] = 1, lanes = 1;
        else if (op == OpTypeInt && len == 4 && w[i + 2] == 32 && !w[i + 3] && !u32) u32 = w[i + 1];
        else if (op == OpTypeBool && len == 2 && !boolean) boolean = w[i + 1];
        else if (op == OpFunction && !fn_at) fn_at = i;
        i += len;
    }
    if (!lanes || !fn_at || !cap_end) goto done;
    // the sites, and the constants they need: lane k and 32 + k as uint, and a zero of each AND's type
    uint32_t kid[2 * MAXK] = {0}, ztype[MAXT] = {0}, zid[MAXT] = {0}; int nz = 0, n = 0;
    uint32_t next = m.bound;
    for (size_t i = fn_at; i < nw; i += w[i] >> 16) {
        uint32_t a, k; if ((w[i] & 0xffff) != OpGroupNonUniformShuffle || (w[i] >> 16) != 6 || !hb_scalar(&m, w[i + 1]) || !hb_match(&m, w[i + 5], &a, &k)) continue;
        if (!kid[k]) kid[k] = next++;
        if (!kid[MAXK + k]) kid[MAXK + k] = next++;
        uint32_t t = hb_ins(&m, a)[1]; int z = 0; while (z < nz && ztype[z] != t) z++;
        if (z == nz) { if (nz == MAXT) continue; ztype[nz] = t; zid[nz++] = next++; }
        n++;
    }
    if (!n) goto done;
    int add_u32 = !u32, add_bool = !boolean;
    if (add_u32) u32 = next++;
    if (add_bool) boolean = next++;
    // the module again: Ballot after the capabilities, the types and constants before the first function, each site as two broadcasts and a select
    uint32_t hdr[5] = {w[0], w[1], w[2], 0, w[4]};
    if (!hb_put(&v, hdr, 5) || !hb_put(&v, w + 5, cap_end - 5)) goto oom;
    if (!ballot) { uint32_t c[2] = {2u << 16 | OpCapability, CapBallot}; if (!hb_put(&v, c, 2)) goto oom; }
    if (!hb_put(&v, w + cap_end, fn_at - cap_end)) goto oom;
    if (add_u32) { uint32_t t[4] = {4u << 16 | OpTypeInt, u32, 32, 0}; if (!hb_put(&v, t, 4)) goto oom; }
    if (add_bool) { uint32_t t[2] = {2u << 16 | OpTypeBool, boolean}; if (!hb_put(&v, t, 2)) goto oom; }
    for (uint32_t k = 0; k < 2 * MAXK; k++) if (kid[k]) { uint32_t c[4] = {4u << 16 | OpConstant, u32, kid[k], k < MAXK ? k : 32 + (k - MAXK)}; if (!hb_put(&v, c, 4)) goto oom; }
    for (int z = 0; z < nz; z++) { uint32_t c[4] = {4u << 16 | OpConstant, ztype[z], zid[z], 0}; if (!hb_put(&v, c, 4)) goto oom; }
    for (size_t i = fn_at; i < nw; i += w[i] >> 16) {
        uint32_t a, k, len = w[i] >> 16; int z = 0;
        if ((w[i] & 0xffff) != OpGroupNonUniformShuffle || len != 6 || !hb_scalar(&m, w[i + 1]) || !hb_match(&m, w[i + 5], &a, &k)) { if (!hb_put(&v, w + i, len)) goto oom; continue; }
        uint32_t t = hb_ins(&m, a)[1]; while (z < nz && ztype[z] != t) z++;
        if (z == nz) { if (!hb_put(&v, w + i, len)) goto oom; continue; }   // (more AND types than MAXT: left as a shuffle)
        uint32_t T = w[i + 1], R = w[i + 2], scope = w[i + 3], val = w[i + 4], b0 = next++, b1 = next++, c = next++;
        uint32_t s[23] = {6u << 16 | OpGroupNonUniformBroadcast, T, b0, scope, val, kid[k],
                          6u << 16 | OpGroupNonUniformBroadcast, T, b1, scope, val, kid[MAXK + k],
                          5u << 16 | OpINotEqual, boolean, c, a, zid[z],
                          6u << 16 | OpSelect, T, R, c, b1, b0};
        if (!hb_put(&v, s, 23)) goto oom;
        (*sites)++;
    }
    v.w[3] = next; o = v.w; *out_nw = v.n; v.w = NULL;
    goto done;
oom:
    snprintf(err, errn, "out of memory"); *sites = 0;
done:
    free(v.w); free(m.def); free(m.lane);
    return o;
}

// vka_spv_quad_swap: shuffles of lane ^ 1, ^ 2 or ^ 3 as quad swaps. The translator writes a guest derivative's read of a neighbour (SHFL.XOR) as a helper with a shuffle of lane
// (lane & 96) | ((lane & 31) ^ p), p a parameter: 1 the horizontal, 2 the vertical, 3 the diagonal neighbour in the quad (its index is the lane mod 4). ir3 makes the shuffle a
// loop of rotates (two to four turns with a branch each) and a quad swap one instruction; PRAGMATA's material shaders have 26 to 66 such calls each (2026-12-24). Where every
// call gives a constant 1, 2 or 3 the shuffle goes; else it stays for the other values. An inactive neighbour is undefined in both forms. With xor set the shuffle becomes
// OpGroupNonUniformShuffleXor by p instead, only where every call gives a constant 1, 2 or 3: the same lane, and one relative shuffle in ir3 (shfl, no loop), which is
// not a quad operation, so it does not ask for helper lanes in full quads
enum { OpFunctionParameter = 55, OpFunctionCall = 57, OpBitwiseXor = 198, OpIEqual = 170, OpGroupNonUniformShuffleXor = 346, OpGroupNonUniformQuadSwap = 366, CapQuad = 68 };
static uint32_t hb_lane_mask(const hb_mod *m, uint32_t id, uint32_t *mask) {   // id is lane & a constant, under casts
    const uint32_t *x = hb_ins(m, hb_strip(m, id));
    if (!x || (x[0] & 0xffff) != OpBitwiseAnd || (x[0] >> 16) != 5) return 0;
    for (int s = 0; s < 2; s++) {
        const uint32_t *l = hb_ins(m, hb_strip(m, x[3 + s]));
        if (hb_const(m, x[4 - s], mask) && l && (l[0] & 0xffff) == OpLoad && l[3] < m->bound && m->lane[l[3]]) return 1;
    }
    return 0;
}
static uint32_t hb_xor_lane(const hb_mod *m, uint32_t idx) {   // the id p of a lane index lane ^ p (p < 32), or 0
    const uint32_t *x = hb_ins(m, hb_strip(m, idx)); uint32_t hi, lo;
    if (!x || (x[0] & 0xffff) != OpBitwiseOr || (x[0] >> 16) != 5) return 0;
    for (int s = 0; s < 2; s++) {
        const uint32_t *y = hb_ins(m, hb_strip(m, x[4 - s]));
        if (!hb_lane_mask(m, x[3 + s], &hi) || !y || (y[0] & 0xffff) != OpBitwiseXor || (y[0] >> 16) != 5) continue;
        for (int t = 0; t < 2; t++) if (hb_lane_mask(m, y[3 + t], &lo) && !(hi & lo) && ((hi | lo) & 127) == 127) return y[4 - t];
    }
    return 0;
}
uint32_t *vka_spv_quad_swap(const uint32_t *w, size_t nw, int xor, size_t *out_nw, int *sites, int *kept, char *err, size_t errn) {
    *sites = *kept = 0; if (errn) err[0] = 0;
    if (nw < 5 || w[0] != 0x07230203) { snprintf(err, errn, "not a SPIR-V module"); return NULL; }
    hb_mod m = {w, nw, w[3], calloc(w[3] ? w[3] : 1, sizeof(uint32_t)), calloc(w[3] ? w[3] : 1, 1)};
    uint32_t *o = NULL, *par = calloc(m.bound ? m.bound : 1, 4), *pfn = calloc(m.bound ? m.bound : 1, 4); hb_vec v = {0};   // a parameter's place + 1 and its function
    if (!m.def || !m.lane || !par || !pfn) { snprintf(err, errn, "out of memory"); goto done; }
    uint32_t u32 = 0, boolean = 0, fn = 0, np = 0; int quad = 0, n = 0; size_t cap_end = 0, fn_at = 0;
    for (size_t i = 5; i < nw;) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16;
        if (!len || i + len > nw) { snprintf(err, errn, "a malformed instruction at word %zu", i); goto done; }
        uint32_t res = op == OpTypeBool || op == OpTypeInt || op == OpTypeFloat ? (len >= 2 ? w[i + 1] : 0)
                     : op == OpConstant || op == OpLoad || op == OpBitcast || op == OpBitwiseAnd || op == OpBitwiseOr || op == OpBitwiseXor ? (len >= 4 ? w[i + 2] : 0) : 0;
        if (res && res < m.bound) m.def[res] = (uint32_t)i;
        if (op == OpCapability && len == 2 && !fn_at) { cap_end = i + len; if (w[i + 1] == CapQuad) quad = 1; }
        else if (op == OpDecorate && len == 4 && w[i + 2] == DecBuiltIn && w[i + 3] == BILane && w[i + 1] < m.bound) m.lane[w[i + 1]] = 1;
        else if (op == OpTypeInt && len == 4 && w[i + 2] == 32 && !w[i + 3] && !u32) u32 = w[i + 1];
        else if (op == OpTypeBool && len == 2 && !boolean) boolean = w[i + 1];
        else if (op == OpFunction) { if (!fn_at) fn_at = i; fn = w[i + 2]; np = 0; }
        else if (op == OpFunctionParameter && w[i + 2] < m.bound) { par[w[i + 2]] = ++np; pfn[w[i + 2]] = fn; }
        i += len;
    }
    if (!fn_at || !cap_end || !u32 || !boolean) goto done;
    for (size_t i = fn_at; i < nw; i += w[i] >> 16) if ((w[i] & 0xffff) == OpGroupNonUniformShuffle && (w[i] >> 16) == 6 && hb_scalar(&m, w[i + 1]) && hb_xor_lane(&m, w[i + 5])) n++;
    if (!n) goto done;
    uint32_t next = m.bound, k[4]; for (int i = 0; i < 4; i++) k[i] = next++;
    uint32_t hdr[5] = {w[0], w[1], w[2], 0, w[4]}, c[2] = {2u << 16 | OpCapability, CapQuad};
    if (!hb_put(&v, hdr, 5) || !hb_put(&v, w + 5, cap_end - 5) || (!quad && !xor && !hb_put(&v, c, 2)) || !hb_put(&v, w + cap_end, fn_at - cap_end)) goto oom;
    for (uint32_t i = 0; i < 4; i++) { uint32_t t[4] = {4u << 16 | OpConstant, u32, k[i], i}; if (!hb_put(&v, t, 4)) goto oom; }
    for (size_t i = fn_at; i < nw; i += w[i] >> 16) {
        uint32_t len = w[i] >> 16, p = (w[i] & 0xffff) == OpGroupNonUniformShuffle && len == 6 && hb_scalar(&m, w[i + 1]) ? hb_xor_lane(&m, w[i + 5]) : 0;
        if (!p) { if (!hb_put(&v, w + i, len)) goto oom; continue; }
        uint32_t c0, T = w[i + 1], R = w[i + 2], S = w[i + 3], val = w[i + 4]; int all = 0, bad = 0;
        if (hb_const(&m, p, &c0)) { all = 1; bad = c0 < 1 || c0 > 3; }
        else if (p < m.bound && par[p]) for (size_t j = fn_at; j < nw; j += w[j] >> 16) if ((w[j] & 0xffff) == OpFunctionCall && w[j + 3] == pfn[p]) {
            uint32_t x = 3 + par[p]; if (x >= w[j] >> 16 || !hb_const(&m, w[j + x], &c0) || c0 < 1 || c0 > 3) bad = 1; else all = 1;
        }
        if (xor) {
            uint32_t s[] = {6u << 16 | OpGroupNonUniformShuffleXor, T, R, S, val, p};
            if (bad || !all) { if (!hb_put(&v, w + i, len)) goto oom; ++*kept; } else { if (!hb_put(&v, s, 6)) goto oom; ++*sites; }
            continue;
        }
        uint32_t rest = next++, h = next++, ve = next++, d = next++, e1 = next++, e2 = next++, e3 = next++, s1 = next++, s2 = next++; bad |= !all;
        uint32_t q[] = {6u << 16 | OpGroupNonUniformQuadSwap, T, h, S, val, k[0], 6u << 16 | OpGroupNonUniformQuadSwap, T, ve, S, val, k[1], 6u << 16 | OpGroupNonUniformQuadSwap, T, d, S, val, k[2],
                        5u << 16 | OpIEqual, boolean, e1, p, k[1], 5u << 16 | OpIEqual, boolean, e2, p, k[2]},
                 r[] = {6u << 16 | OpGroupNonUniformShuffle, T, rest, S, val, w[i + 5], 5u << 16 | OpIEqual, boolean, e3, p, k[3], 6u << 16 | OpSelect, T, s2, e3, d, rest},
                 t[] = {6u << 16 | OpSelect, T, s1, e2, ve, bad ? s2 : d, 6u << 16 | OpSelect, T, R, e1, h, s1};
        if (!hb_put(&v, q, sizeof q / 4) || (bad && !hb_put(&v, r, sizeof r / 4)) || !hb_put(&v, t, sizeof t / 4)) goto oom;
        ++*sites; *kept += bad;
    }
    if (!*sites) { *kept = 0; goto done; }
    v.w[3] = next; o = v.w; *out_nw = v.n; v.w = NULL;
    goto done;
oom:
    snprintf(err, errn, "out of memory"); *sites = *kept = 0;
done:
    free(v.w); free(m.def); free(m.lane); free(par); free(pfn);
    return o;
}

// vka_spv_last_lane: the value of the last active lane of each 32-lane half, read by lane number. A guest warp names a leader (its last active lane) and shares the leader's value: the
// translator writes FindUMsb of the half's word of a ballot of true, and a helper with a shuffle of lane (lane & 96) | that. One lane is read per half, but ir3 sees another distance
// in every lane and makes the shuffle a loop of about 32 rotates. Where every call of the helper gives such a number, made in the call's block or in one that leads to it through merges
// of selections only (the lanes active at the call are then among those of the ballot, so the last one, where still active, is still the last),
// the shuffle becomes two reads by lane (OpSubgroupReadInvocationKHR, one instruction each: its lane may be a value, which OpGroupNonUniformBroadcast allows from SPIR-V 1.5 only)
// of the last lanes a new ballot in the helper gives, and a select. For exactly 64 lanes. The helper's lane arithmetic is run for all lanes and numbers to know that it is this one
enum { OpExtension = 10, OpExtInstImport = 11, OpExtInst = 12, OpConstantTrue = 41, OpCompositeExtract = 81, OpShiftRightLogical = 194, 
       OpNot = 200, OpSelectionMerge = 247, OpLabel = 248, OpGroupNonUniformBallot = 339, OpSubgroupReadInvocationKHR = 4432, CapSubgroupBallotKHR = 4423, FindUMsb = 75 };
typedef struct { hb_mod m; uint32_t *blk, *par, *pfn, *merge, glsl; } ll_mod;   // blk[id]: the block (its label) of a value; merge[label]: that of its selection; par / pfn: a parameter's place + 1 and its function
static int ll_eval(const ll_mod *l, uint32_t id, uint32_t lane, uint32_t p, uint32_t x, uint32_t kp, uint32_t k, int depth, uint32_t *r) {   // parameter p is x, parameter kp is k
    if (id >= l->m.bound || depth > 24) return 0;
    if (l->par[id]) { if (l->par[id] == p) *r = x; else if (l->par[id] == kp) *r = k; else return 0; return 1; }
    const uint32_t *i = hb_ins(&l->m, id); uint32_t a, b; if (!i) return 0;
    switch (i[0] & 0xffff) {
        case OpConstant: if (i[0] >> 16 != 4) return 0; *r = i[3]; return 1;
        case OpLoad: if (i[3] >= l->m.bound || !l->m.lane[i[3]]) return 0; *r = lane; return 1;
        case OpBitcast: return ll_eval(l, i[3], lane, p, x, kp, k, depth + 1, r);
        case OpNot: if (!ll_eval(l, i[3], lane, p, x, kp, k, depth + 1, &a)) return 0; *r = ~a; return 1;
        case OpBitwiseAnd: case OpBitwiseOr: case OpBitwiseXor: case OpShiftRightLogical: break;
        default: return 0;
    }
    if (!ll_eval(l, i[3], lane, p, x, kp, k, depth + 1, &a) || !ll_eval(l, i[4], lane, p, x, kp, k, depth + 1, &b)) return 0;
    switch (i[0] & 0xffff) {
        case OpBitwiseAnd: *r = a & b; return 1;
        case OpBitwiseOr: *r = a | b; return 1;
        case OpBitwiseXor: *r = a ^ b; return 1;
        default: if (b > 31) return 0; *r = a >> b; return 1;
    }
}
static int ll_ballot(const ll_mod *l, uint32_t id, uint32_t word, uint32_t blk, uint32_t *ballot) {   // word of a ballot of true made in block blk
    const uint32_t *x = hb_ins(&l->m, hb_strip(&l->m, id));
    if (!x || (x[0] & 0xffff) != OpCompositeExtract || (x[0] >> 16) != 5 || x[4] != word) return 0;
    const uint32_t *b = hb_ins(&l->m, x[3]), *t = b && (b[0] & 0xffff) == OpGroupNonUniformBallot ? hb_ins(&l->m, b[4]) : NULL;
    if (!t || (t[0] & 0xffff) != OpConstantTrue ) return 0;
    uint32_t at = l->blk[x[3]]; for (int n = 0; at && at != blk; n++) { if (n == 64) return 0; at = l->merge[at]; }
    if (!at) return 0;
    *ballot = x[3]; return 1;
}
static int ll_last(const ll_mod *l, uint32_t id, uint32_t blk, uint32_t *ballot) {   // id is FindUMsb(lane & 32 ? ballot.y : ballot.x)
    const hb_mod *m = &l->m; const uint32_t *x = hb_ins(m, hb_strip(m, id)); uint32_t v, b2;
    if (!x || (x[0] & 0xffff) != OpExtInst || (x[0] >> 16) != 6 || x[3] != l->glsl || x[4] != FindUMsb) return 0;
    x = hb_ins(m, hb_strip(m, x[5])); if (!x || (x[0] & 0xffff) != OpSelect) return 0;
    const uint32_t *c = hb_ins(m, x[3]); if (!c || (c[0] & 0xffff) != OpINotEqual || !hb_const(m, c[4], &v) || v) return 0;
    c = hb_ins(m, hb_strip(m, c[3])); if (!c || (c[0] & 0xffff) != OpBitwiseAnd || !hb_const(m, c[4], &v) || v != 32) return 0;
    c = hb_ins(m, hb_strip(m, c[3])); if (!c || (c[0] & 0xffff) != OpLoad || c[3] >= m->bound || !m->lane[c[3]]) return 0;
    return ll_ballot(l, x[4], 1, blk, ballot) && ll_ballot(l, x[5], 0, blk, &b2);
}
uint32_t *vka_spv_last_lane(const uint32_t *w, size_t nw, size_t *out_nw, int *sites, char *err, size_t errn) {
    *sites = 0; if (errn) err[0] = 0;
    if (nw < 5 || w[0] != 0x07230203) { snprintf(err, errn, "not a SPIR-V module"); return NULL; }
    size_t nb = w[3] ? w[3] : 1;
    ll_mod l = {{w, nw, w[3], calloc(nb, 4), calloc(nb, 1)}, calloc(nb, 4), calloc(nb, 4), calloc(nb, 4), calloc(nb, 4), 0}; hb_mod *m = &l.m;
    uint32_t *o = NULL, *site = NULL, u32 = 0, boolean = 0, fn = 0, np = 0, blk = 0; hb_vec v = {0}; int cap = 0, ns = 0; size_t cap_end = 0, fn_at = 0;
    if (!m->def || !m->lane || !l.blk || !l.par || !l.pfn || !l.merge) { snprintf(err, errn, "out of memory"); goto done; }
    for (size_t i = 5; i < nw;) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, res = 0;
        if (!len || i + len > nw) { snprintf(err, errn, "a malformed instruction at word %zu", i); goto done; }
        switch (op) {
            case OpTypeBool: case OpTypeInt: case OpTypeFloat: if (len >= 2) res = w[i + 1]; break;
            case OpConstantTrue: if (len == 3) res = w[i + 2]; break;
            case OpConstant: case OpLoad: case OpBitcast: case OpNot: if (len >= 4) res = w[i + 2]; break;
            case OpBitwiseAnd: case OpBitwiseOr: case OpBitwiseXor: case OpShiftRightLogical: case OpINotEqual: case OpCompositeExtract: case OpGroupNonUniformBallot: if (len == 5) res = w[i + 2]; break;
            case OpSelect: case OpExtInst: if (len >= 6) res = w[i + 2]; break;
        }
        if (res && res < m->bound) m->def[res] = (uint32_t)i, l.blk[res] = blk;
        if (op == OpCapability && len == 2 && !fn_at) { cap_end = i + len; if (w[i + 1] == CapSubgroupBallotKHR) cap = 1; }
        else if (op == OpExtInstImport && len == 6 && !memcmp(w + i + 2, "GLSL.std.450", 13)) l.glsl = w[i + 1];
        else if (op == OpDecorate && len == 4 && w[i + 2] == DecBuiltIn && w[i + 3] == BILane && w[i + 1] < m->bound) m->lane[w[i + 1]] = 1;
        else if (op == OpTypeInt && len == 4 && w[i + 2] == 32 && !w[i + 3] && !u32) u32 = w[i + 1];
        else if (op == OpTypeBool && len == 2 && !boolean) boolean = w[i + 1];
        else if (op == OpFunction) { if (!fn_at) fn_at = i; fn = w[i + 2]; np = 0; }
        else if (op == OpFunctionParameter && w[i + 2] < m->bound) { l.par[w[i + 2]] = ++np; l.pfn[w[i + 2]] = fn; }
        else if (op == OpLabel) blk = w[i + 1];
        else if (op == OpSelectionMerge && blk < m->bound && w[i + 1] < m->bound) l.merge[blk] = w[i + 1];
        i += len;
    }
    if (!fn_at || !cap_end || !u32 || !boolean || !l.glsl) goto done;
    // the sites: a shuffle in the one block of its function, and what every call gives for the parameter its lane comes from
    enum { MAXS = 8 }; if (!(site = calloc(MAXS * 2, 4))) { snprintf(err, errn, "out of memory"); goto done; }   // place, the ballot of a call
    uint32_t labels = 0, cur = 0; blk = 0;
    for (size_t i = fn_at; i < nw && ns < MAXS; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff; if (op == OpFunction) { cur = w[i + 2]; labels = 0; } else if (op == OpLabel) labels++;
        if (op != OpGroupNonUniformShuffle || (w[i] >> 16) != 6 || !hb_scalar(m, w[i + 1]) || (hb_ins(m, w[i + 1])[0] & 0xffff) == OpTypeBool || labels != 1) continue;
        const uint32_t *ix = hb_ins(m, w[i + 5]); if (!ix || ix[1] != u32) continue;
        size_t j = i; while (j < nw && (w[j] & 0xffff) != 56 && (w[j] & 0xffff) != OpLabel) j += w[j] >> 16;
        if (j >= nw || (w[j] & 0xffff) != 56) continue;   // (another block follows)
        int ok = 0, no = 0; uint32_t ballot = 0; blk = 0;
        for (size_t c = 5; c < nw && !no; c += w[c] >> 16) {
            if ((w[c] & 0xffff) == OpLabel) blk = w[c + 1];
            uint32_t n = w[c] >> 16; if ((w[c] & 0xffff) != OpFunctionCall || w[c + 3] != cur) continue;
            uint32_t p = 0; for (uint32_t a = 4; a < n && !p; a++) if (ll_last(&l, w[c + a], blk, &ballot)) p = a - 3;
            if (!p) { no = 1; break; }
            int fits = 0;
            for (uint32_t a = 4; a <= n && !fits; a++) {   // the parameter beside it (the mask); a == n: none is needed
                uint32_t k = 0, r; if (a - 3 == p || (a < n && !hb_const(m, w[c + a], &k))) continue;
                fits = 1; for (uint32_t t = 0; t < 64 * 32 && fits; t++) fits = ll_eval(&l, w[i + 5], t >> 5, p, t & 31, a < n ? a - 3 : 0, k, 0, &r) && r == ((t >> 5 & 32) | (t & 31));
            }
            if (fits) ok = 1; else no = 1;
        }
        if (ok && !no) { site[ns * 2] = (uint32_t)i; site[ns * 2 + 1] = ballot; ns++; }
    }
    if (!ns) goto done;
    uint32_t next = m->bound, k0 = next++, k31 = next++, k32 = next++, hdr[5] = {w[0], w[1], w[2], 0, w[4]};
    uint32_t cp[2] = {2u << 16 | OpCapability, CapSubgroupBallotKHR}, ex[7] = {7u << 16 | OpExtension}; memcpy(ex + 1, "SPV_KHR_shader_ballot", 22);
    uint32_t ks[12] = {4u << 16 | OpConstant, u32, k0, 0, 4u << 16 | OpConstant, u32, k31, 31, 4u << 16 | OpConstant, u32, k32, 32};
    if (!hb_put(&v, hdr, 5) || !hb_put(&v, w + 5, cap_end - 5) || (!cap && (!hb_put(&v, cp, 2) || !hb_put(&v, ex, 7))) || !hb_put(&v, w + cap_end, fn_at - cap_end) || !hb_put(&v, ks, 12)) goto oom;
    for (size_t i = fn_at; i < nw; i += w[i] >> 16) {
        int s = 0; while (s < ns && site[s * 2] != i) s++;
        if (s == ns) { if (!hb_put(&v, w + i, w[i] >> 16)) goto oom; continue; }
        const uint32_t *b = hb_ins(m, site[s * 2 + 1]); uint32_t T = w[i + 1], R = w[i + 2], val = w[i + 4], n = next; next += 12;
        uint32_t q[] = {5u << 16 | OpGroupNonUniformBallot, b[1], n, b[3], b[4],
                        5u << 16 | OpCompositeExtract, u32, n + 1, n, 0, 5u << 16 | OpCompositeExtract, u32, n + 2, n, 1,
                        6u << 16 | OpExtInst, u32, n + 3, l.glsl, FindUMsb, n + 1, 6u << 16 | OpExtInst, u32, n + 4, l.glsl, FindUMsb, n + 2,
                        5u << 16 | OpBitwiseAnd, u32, n + 5, n + 3, k31, 5u << 16 | OpBitwiseAnd, u32, n + 6, n + 4, k31, 5u << 16 | OpBitwiseOr, u32, n + 7, n + 6, k32,   // (& 31: a half with no active lane)
                        5u << 16 | OpSubgroupReadInvocationKHR, T, n + 8, val, n + 5, 5u << 16 | OpSubgroupReadInvocationKHR, T, n + 9, val, n + 7,
                        5u << 16 | OpBitwiseAnd, u32, n + 10, w[i + 5], k32, 5u << 16 | OpINotEqual, boolean, n + 11, n + 10, k0, 6u << 16 | OpSelect, T, R, n + 11, n + 9, n + 8};
        if (!hb_put(&v, q, sizeof q / 4)) goto oom;
        ++*sites;
    }
    v.w[3] = next; o = v.w; *out_nw = v.n; v.w = NULL;
    goto done;
oom:
    snprintf(err, errn, "out of memory"); *sites = 0;
done:
    free(v.w); free(site); free(m->def); free(m->lane); free(l.blk); free(l.par); free(l.pfn); free(l.merge);
    return o;
}
