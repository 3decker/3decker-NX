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

// vka_spv_early_z: EarlyFragmentTests on a pixel shader that stores to memory. Vulkan tests such a shader's fragments after it has run (its stores must happen for hidden fragments
// too), so ir3 turns the early test and the low resolution depth test off for its draws and every hidden fragment is shaded in full. forced: the guest's shader asks for early tests
// (NVN2 control +0x5a, vka_early_z.inc), which is then what the guest does; its discards, if any, do not matter. Not forced: only a shader without discards (*kind 1) or with the alpha
// test's alone, under the specialization constant alpha_spec (*kind 2: right only with that test off); alpha to coverage needs the module as it was in both. The colour and depth are the
// same then, but the stores of hidden fragments no longer happen. Refused (NULL, err empty): no store, a depth, stencil or sample mask output, the mode there already
enum { EZ_EntryPoint = 15, EZ_ExecutionMode = 16, EZ_TypePointer = 32, EZ_SpecConstant = 50, EZ_Variable = 59, EZ_Store = 62, EZ_CopyMemory = 63, EZ_CopyMemorySized = 64, EZ_ImageWrite = 99,
       EZ_Kill = 252, EZ_Terminate = 4416, EZ_Demote = 5380, EZ_AtomicStore = 228, EZ_Fragment = 4, EZ_Early = 9, EZ_DepthReplacing = 12, EZ_StencilRefReplacing = 5027 };
static int ez_mem(uint32_t sc) { return sc == 2 || sc == 11 || sc == 12 || sc == 5349; }   // Uniform, Image, StorageBuffer, PhysicalStorageBuffer
static uint32_t ez_ptr_class(const hb_mod *m, uint32_t ptr) {   // the storage class of a pointer value; Uniform if it is not known
    const uint32_t *x = hb_ins(m, ptr), *t = x ? hb_ins(m, x[1]) : NULL;
    return t && (t[0] & 0xffff) == EZ_TypePointer ? t[2] : 2;
}
static uint32_t ez_written(const uint32_t *x) {   // the pointer an instruction writes through, 0 none
    uint32_t op = x[0] & 0xffff, len = x[0] >> 16;
    if ((op == EZ_Store || op == EZ_CopyMemory || op == EZ_CopyMemorySized || op == EZ_AtomicStore) && len >= 3) return x[1];
    return ((op >= 229 && op <= 242) || op == 5614 || op == 5615 || op == 6035) && len >= 4 ? x[3] : 0;
}
static int ez_index(hb_mod *m, const uint32_t *w, size_t nw, char *err, size_t errn) {   // def[] of every instruction that has a result type, and of the types
    *m = (hb_mod){w, nw, nw >= 5 ? w[3] : 0, NULL, NULL};
    if (nw < 5 || w[0] != 0x07230203 || !m->bound || m->bound > 1u << 22) { snprintf(err, errn, "not a SPIR-V module"); return 0; }
    if (!(m->def = calloc(m->bound, sizeof *m->def))) { snprintf(err, errn, "out of memory"); return 0; }
    for (size_t i = 5; i < nw;) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16;
        if (!len || i + len > nw) { snprintf(err, errn, "bad instruction at word %zu", i); free(m->def); m->def = NULL; return 0; }
        int store = op == EZ_Store || op == EZ_CopyMemory || op == EZ_CopyMemorySized || op == EZ_AtomicStore || op == EZ_ImageWrite;
        if (op >= 19 && op <= 39 && len >= 2 && w[i + 1] < m->bound) m->def[w[i + 1]] = (uint32_t)i;
        else if (op >= 41 && !store && op != 71 && op != 72 && len >= 3 && w[i + 1] < m->bound && w[i + 2] < m->bound && m->def[w[i + 1]] && !m->def[w[i + 2]]) {
            uint32_t t = w[m->def[w[i + 1]]] & 0xffff; if (t >= 19 && t <= 39) m->def[w[i + 2]] = (uint32_t)i;
        }
        i += len;
    }
    return 1;
}
uint32_t *vka_spv_early_z(const uint32_t *w, size_t nw, int forced, uint32_t alpha_spec, size_t *out_nw, int *kind, char *err, size_t errn) {
    *kind = 0; if (errn) err[0] = 0;
    hb_mod m; if (!ez_index(&m, w, nw, err, errn)) return NULL;
    size_t at = 0; uint32_t entry = 0; int kills = 0, stores = 0, aspec = 0, no = 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, p;
        if (op == EZ_EntryPoint && len >= 4) { if (w[i + 1] != EZ_Fragment || entry) no = 1; entry = w[i + 2]; at = i + len; }
        else if (op == EZ_ExecutionMode && len >= 3 && (w[i + 2] == EZ_Early || w[i + 2] == EZ_DepthReplacing || w[i + 2] == EZ_StencilRefReplacing)) no = 1;
        else if (op == OpDecorate && len >= 4 && w[i + 2] == 1 && w[i + 3] == alpha_spec) aspec = 1;
        else if (op == OpDecorate && len >= 4 && w[i + 2] == DecBuiltIn && (w[i + 3] == 22 || w[i + 3] == 5014 || w[i + 3] == 20)) {   // FragDepth, FragStencilRef; SampleMask as an output
            const uint32_t *v = hb_ins(&m, w[i + 1]); if (!v || (v[0] & 0xffff) != EZ_Variable || v[3] == 3) no = 1;
        }
        else if (op == EZ_Kill || op == EZ_Terminate || op == EZ_Demote) kills++;
        else if (op == EZ_ImageWrite) stores = 1;
        else if ((p = ez_written(w + i)) && ez_mem(ez_ptr_class(&m, p))) stores = 1;
    }
    free(m.def);
    if (no || !entry || !stores || (!forced && kills && !(kills == 1 && aspec))) return NULL;
    hb_vec v = {0}; uint32_t x[] = {3u << 16 | EZ_ExecutionMode, entry, EZ_Early};
    if (!hb_put(&v, w, at) || !hb_put(&v, x, 3) || !hb_put(&v, w + at, nw - at)) { free(v.w); snprintf(err, errn, "out of memory"); return NULL; }
    *kind = kills && !forced ? 2 : 1; *out_nw = v.n; return v.w;
}

// vka_spv_ro_buffers: NonWritable on the storage buffers a module that writes some memory only reads. Without it Mesa takes every buffer of such a module as one that may change (nir_opt_access:
// a buffer is read-only if the module writes none at all, or if it is decorated), and ir3 then reads it with ldib, past the texture cache, each read where it stands, and not with isam,
// merged with equal reads or moved to the preamble. Taken: a variable used only by access chains that end in loads or OpArrayLength. Left: one a pointer of which goes anywhere else, one decorated
// Coherent or Volatile, one at the set and binding of a variable that is not taken (another view of the same buffer). Two bindings the game gives the same memory cannot be seen here: a
// shader that waits for its own write through the other one would not see it
enum { RO_ArrayLength = 68, RO_AccessChain = 65, RO_InBoundsAccessChain = 66, RO_Name = 5, RO_MemberName = 6, RO_GroupDecorate = 74, RO_GroupMemberDecorate = 75, RO_DecorateId = 332 };
uint32_t *vka_spv_ro_buffers(const uint32_t *w, size_t nw, size_t *out_nw, int *marked, char *err, size_t errn) {
    *marked = 0; if (errn) err[0] = 0;
    hb_mod m; if (!ez_index(&m, w, nw, err, errn)) return NULL;
    uint32_t *root = calloc(m.bound, 4), *set = calloc(m.bound, 4), *bind = calloc(m.bound, 4); uint8_t *st = calloc(m.bound, 1), *blk = calloc(m.bound, 1);   // st: 1 a storage buffer, 2 not to be marked
    size_t at = 0; int stores = 0, group = 0; hb_vec v = {0};
    if (!root || !set || !bind || !st || !blk) { snprintf(err, errn, "out of memory"); goto done; }
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16;
        if (op == RO_GroupDecorate || op == RO_GroupMemberDecorate) group = 1;
        if ((op == OpDecorate || op == 72) && !at) at = i;
        if (op != OpDecorate || len < 3 || w[i + 1] >= m.bound) continue;
        uint32_t id = w[i + 1], d = w[i + 2];
        if (d == 34 && len >= 4) set[id] = w[i + 3] + 1; else if (d == 33 && len >= 4) bind[id] = w[i + 3] + 1;
        else if (d == 3) blk[id] = 1;                                        // BufferBlock
        else if (d == 21 || d == 23 || d == 24) st[id] |= 2;                 // Volatile, Coherent, NonWritable already
    }
    if (group || !at) goto done;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, p;
        if (op == EZ_Variable && len >= 4 && w[i + 2] < m.bound) {
            uint32_t id = w[i + 2]; const uint32_t *t = hb_ins(&m, w[i + 1]), *s = t && (t[0] & 0xffff) == EZ_TypePointer ? hb_ins(&m, t[3]) : NULL;
            while (s && ((s[0] & 0xffff) == 28 || (s[0] & 0xffff) == 29)) s = hb_ins(&m, s[2]);   // arrays of buffers
            if (w[i + 3] == 12 || (w[i + 3] == 2 && s && blk[s[1]])) { st[id] |= 1; root[id] = id; }
            continue;
        }
        if (op == EZ_ImageWrite) stores = 1;
        if ((p = ez_written(w + i)) && ez_mem(ez_ptr_class(&m, p))) stores = 1;
        if (op < OpFunction || op == OpDecorate || op == 72 || op == RO_DecorateId) continue;   // names, types, constants, the entry point's interface
        if ((op == RO_AccessChain || op == RO_InBoundsAccessChain) && len >= 4 && w[i + 3] < m.bound && w[i + 2] < m.bound) { root[w[i + 2]] = root[w[i + 3]]; continue; }
        if ((op == OpLoad || op == RO_ArrayLength) && len >= 4) {
            if (op == OpLoad && len >= 5 && (w[i + 4] & 1) && w[i + 3] < m.bound) st[root[w[i + 3]]] |= 2;   // a Volatile load
            continue;
        }
        for (uint32_t k = 1; k < len; k++) if (!(op == 12 && k == 4) && w[i + k] < m.bound && root[w[i + k]]) st[root[w[i + k]]] |= 2;   // any other use (a literal that looks like one only leaves a buffer as it was)
    }
    if (!stores) goto done;
    for (uint32_t a = 1; a < m.bound; a++) if (st[a] == 3) for (uint32_t b = 1; b < m.bound; b++) if (st[b] == 1 && set[a] == set[b] && bind[a] == bind[b]) st[b] = 7;
    if (!hb_put(&v, w, at)) { snprintf(err, errn, "out of memory"); goto done; }
    for (uint32_t a = 1; a < m.bound; a++) if (st[a] == 1) {
        uint32_t x[] = {3u << 16 | OpDecorate, a, 24};
        if (!hb_put(&v, x, 3)) { snprintf(err, errn, "out of memory"); *marked = 0; goto done; }
        ++*marked;
    }
    if (*marked && !hb_put(&v, w + at, nw - at)) { snprintf(err, errn, "out of memory"); *marked = 0; }
done:
    free(root); free(set); free(bind); free(st); free(blk); free(m.def);
    if (!*marked) { free(v.w); return NULL; }
    *out_nw = v.n; return v.w;
}
