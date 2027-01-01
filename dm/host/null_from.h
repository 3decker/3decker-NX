// 3DECKER-NX: where the null behind a crash came from, as one line of the crash report. SnowRunner (reports #3285, #3287, #3303, #3333, #3347, #3388, #2800) ends at one
// instruction of its own, on every driver, reading address 0: the registers say that a pointer was null, not which variable held it nor who should have set it.
// From the faulting instruction this walks back over the game's code to what last wrote the pointer's register and says where it was read from ("[main+0x...], which holds 0
// now") or which call answered it. Offsets and register numbers only, never the game's instructions nor the contents of its memory (a pointer cell is "0" or "not 0").
// It runs once, in the crash handler, over a fixed window of code copied beforehand; memory is read through the caller's function, which fails instead of faulting.
// No POSIX and no host symbols: the unit test (tests/t_null_from.c) runs on any host.
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define NF_SIDE 128              // instructions looked at on each side of the faulting one
#define NF_PATH 96               // instructions walked back
#define NF_LINKS 3               // pointers followed: a null, the object it was read from, that one's origin...
typedef struct {
    const uint32_t *w; int n;    // the code window
    uint64_t at;                 // address of w[0]
    const uint64_t *x;           // x0-x30 at the crash
    uint64_t sp;
    int (*rd)(uint64_t a, void *out, size_t len);        // 0: read (plat_mem_read)
    void (*name)(uint64_t a, char *b, size_t n);         // an address as module+offset
    int path[NF_PATH], np, joined;                       // the instructions run before the fault, the last one first; the first index another path may enter at (-1: none)
} null_from;

enum { NF_NO, NF_MOV, NF_ADD, NF_ADR, NF_LOAD, NF_CALL, NF_OTHER };
typedef struct { int kind, rn; int64_t imm; } nf_def;    // NF_MOV / NF_ADD: rn + imm; NF_ADR: the address imm; NF_LOAD: [rn + imm] (rn -1: the address imm); rn 31: sp

static inline int64_t nf_sx(uint64_t v, int bits) { uint64_t m = 1ull << (bits - 1); v &= (m << 1) - 1; return (int64_t)((v ^ m) - m); }
// A direct branch inside a function (B, B.cond, CBZ / CBNZ, TBZ / TBNZ): its distance in instructions, 0: not one
static inline int nf_branch(uint32_t w) {
    if ((w & 0xfc000000u) == 0x14000000u) return (int)nf_sx(w, 26);
    if ((w & 0xff000010u) == 0x54000000u || (w & 0x7e000000u) == 0x34000000u) return (int)nf_sx(w >> 5, 19);
    if ((w & 0x7e000000u) == 0x36000000u) return (int)nf_sx(w >> 5, 14);
    return 0;
}
static inline int nf_call(uint32_t w) { return (w & 0xfc000000u) == 0x94000000u || (w & 0xfffffc1fu) == 0xd63f0000u || (w & 0xfffff800u) == 0xd63f0800u || (w & 0xfffff000u) == 0xd73f0000u; }
static inline int nf_ends(uint32_t w) {   // nothing runs on past it: B, BR, RET, BRK, UDF
    if ((w & 0xfc000000u) == 0x14000000u || (w & 0xfe000000u) == 0xd6000000u) return !nf_call(w);
    return (w & 0xffe0001fu) == 0xd4200000u || !(w >> 16);
}
// A load or store's address: 1 with rn and imm (rm -1, or the index register of a register offset), 0: w is not one this reads
static inline int nf_addr(uint32_t w, int *rn, int64_t *imm, int *rm) {
    unsigned size = w >> 30, v = (w >> 26) & 1, opc = (w >> 22) & 3; *rn = (int)((w >> 5) & 31); *imm = 0; *rm = -1;
    if ((w & 0x3f000000u) == 0x08000000u) return 1;                                       // exclusive, ordered, compare and swap: [Xn]
    if ((w & 0x3a000000u) == 0x28000000u) {                                               // pairs
        int sc = v ? 2 + (int)size : size & 2 ? 3 : 2;
        *imm = ((w >> 23) & 3) == 1 ? 0 : nf_sx(w >> 15, 7) * (1 << sc); return 1; }
    if ((w & 0x3a000000u) != 0x38000000u) return 0;
    if (w & 0x01000000u) { *imm = (int64_t)((w >> 10) & 0xfff) << (v && (opc & 2) ? 4 : size); return 1; }
    if (!(w & 0x00200000u)) { if (((w >> 10) & 3) != 1) *imm = nf_sx(w >> 12, 9); return 1; }   // unscaled, before; after: the address is the base itself
    if (((w >> 10) & 3) == 2) *rm = (int)((w >> 16) & 31);
    else if ((w >> 10) & 1) return 0;                                                     // LDRAA / LDRAB
    return 1;
}
// What w does to register r. Anything unsure is NF_OTHER: a wrong origin would be worse than none
static inline nf_def nf_writes(uint32_t w, uint64_t pc, int r) {
    nf_def no = {NF_NO, -1, 0}, other = {NF_OTHER, -1, 0}; int rd = (int)(w & 31), rn = (int)((w >> 5) & 31);
    if (nf_call(w)) return r <= 18 || r == 30 ? (nf_def){NF_CALL, -1, 0} : no;
    if ((w & 0xffe0001fu) == 0xd4000001u) return r <= 7 ? other : no;                       // SVC
    if ((w & 0x1c000000u) == 0x10000000u) {                                               // data processing, immediate
        if (rd != r) return no;
        if ((w & 0x1f000000u) == 0x10000000u) {
            int64_t i = nf_sx(((w >> 5) & 0x7ffff) << 2 | ((w >> 29) & 3), 21);
            return (nf_def){NF_ADR, -1, w >> 31 ? (int64_t)(pc & ~4095ull) + i * 4096 : (int64_t)pc + i}; }
        if ((w & 0x9f800000u) == 0x91000000u) {                                           // 64-bit ADD / SUB
            int64_t i = (int64_t)((w >> 10) & 0xfff) << ((w >> 22) & 1 ? 12 : 0);
            return (nf_def){NF_ADD, rn, (w >> 30) & 1 ? -i : i}; }
        return other;
    }
    if ((w & 0x0e000000u) == 0x0a000000u) {                                               // data processing, register
        if ((w & 0x1fe00000u) == 0x1a400000u || rd != r) return no;                         // CCMP / CCMN write flags only
        if ((w & 0xffe0ffe0u) == 0xaa0003e0u) return ((w >> 16) & 31) == 31 ? other : (nf_def){NF_MOV, (int)((w >> 16) & 31), 0};
        return other;
    }
    if ((w & 0x3b000000u) == 0x18000000u) return rd == r && !((w >> 26) & 1) && w >> 30 != 3 ? (w >> 30 == 1 ? (nf_def){NF_LOAD, -1, (int64_t)pc + nf_sx(w >> 5, 19) * 4} : other) : no;
    if ((w & 0x0a000000u) == 0x08000000u) {                                               // loads and stores
        unsigned v = (w >> 26) & 1, size = w >> 30, opc = (w >> 22) & 3; int b, m; int64_t i; int ok = nf_addr(w, &b, &i, &m);
        if ((w & 0x3a000000u) == 0x28000000u) {
            int pair = !v && (w >> 22 & 1), rt2 = (int)((w >> 10) & 31);
            if (r == rn && (w >> 23 & 1)) return other;                                   // the base moves too
            if (!pair || (rd != r && rt2 != r)) return no;
            return size == 2 ? (nf_def){NF_LOAD, b, i + (rd == r ? 0 : 8)} : other;
        }
        if ((w & 0x3a000000u) == 0x38000000u && !(w & 0x01000000u)) {
            int k = (w >> 10) & 3, reg = (w >> 21) & 1;
            if (!reg && (k & 1) && r == rn) return other;                                 // the base moves too
            if (rd == r && (w & 0xfffffc00u) == 0xf8bfc000u) return (nf_def){NF_LOAD, rn, 0};   // LDAPR
            if (reg && k != 2) return !v && (rd == r || ((k & 1) && r == rn)) ? other : no;   // atomics, LDRAA
        }
        if ((w & 0x3a000000u) == 0x38000000u) {
            if (v || !opc || rd != r || (size == 3 && opc == 2)) return no;               // a store, a prefetch
            return ok && m < 0 && size == 3 && opc == 1 ? (nf_def){NF_LOAD, b, i} : other;
        }
        if (rd == r && ((w & 0xfffffc00u) == 0xc8dffc00u)) return (nf_def){NF_LOAD, b, 0};   // LDAR
        if (!v && (rd == r || (int)((w >> 16) & 31) == r || ((w >> 21 & 1) && ((int)((w >> 10) & 31) == r || rn == r)))) return other;   // exclusives, their pairs, tags and the rest
        return v && (w >> 23 & 1) && r == rn ? other : no;                                // LD1 and its kin with a moving base
    }
    if ((w & 0xffc00000u) == 0xd5000000u) return (w >> 21 & 1) && rd == r ? other : no;     // MRS, SYSL
    if ((w & 0x0e000000u) == 0x0e000000u && rd == r) {                                    // floating point to a general register
        unsigned op = (w >> 16) & 7;
        if ((w & 0x7f20fc00u) == 0x1e200000u || (w & 0x7f200000u) == 0x1e000000u) return op == 2 || op == 3 || op == 7 ? no : other;
        if ((w & 0xbfe0fc00u) == 0x0e003c00u || (w & 0xbfe0fc00u) == 0x0e002c00u) return other;   // UMOV, SMOV
    }
    return no;
}
// The instructions run before index from, as far as the code tells
static inline void nf_walk(null_from *f, int from) {
    int cur = from; f->np = 0; f->joined = -1;
    while (f->np < NF_PATH) {
        int in = 0, src = -1;
        for (int i = 0; i < f->n; i++) { int d = nf_branch(f->w[i]); if (d && i + d == cur) { in++; src = i; } }
        if (cur > 0 && !nf_ends(f->w[cur - 1])) { if (in && f->joined < 0) f->joined = f->np; cur--; }
        else if (in == 1 && cur > 0) {                                                    // only one jump leads here
            int d = nf_branch(f->w[cur - 1]);                                             // (a jump out of sight may be one of the host's patches, which come back)
            if (d && (cur - 1 + d < 0 || cur - 1 + d >= f->n) && f->joined < 0) f->joined = f->np;
            cur = src;
        }
        else break;
        f->path[f->np++] = cur;
    }
}
static inline int nf_find(const null_from *f, int from, int r, nf_def *d) {   // the path index of the last write to r before from, -1: none in sight
    for (int k = from; k < f->np; k++) { int i = f->path[k]; *d = nf_writes(f->w[i], f->at + (uint64_t)i * 4, r); if (d->kind != NF_NO) return k; }
    return -1;
}
// Register r's value before path index from. A register nothing wrote since keeps its value of the crash; 0: not known. A pointer read again is read as memory is now
static inline int nf_value(const null_from *f, int from, int r, int deep, uint64_t *out) {
    nf_def d = {0}, e; int later = 0;                                                     // later: written again before the fault, so the crash's value is another one
    if (r < 0 || deep > 6) return 0;
    for (int i = 0; i < from; i++) { int j = f->path[i]; e = nf_writes(f->w[j], f->at + (uint64_t)j * 4, r); if (e.kind != NF_NO) later = 1; }
    if (!later) { *out = r == 31 ? f->sp : f->x[r]; return 1; }
    int k = r == 31 ? -1 : nf_find(f, from, r, &d);
    if (k < 0) return 0;
    if (d.kind == NF_ADR) { *out = (uint64_t)d.imm; return 1; }
    uint64_t b = 0;
    if (d.kind != NF_MOV && d.kind != NF_ADD && d.kind != NF_LOAD) return 0;
    if (d.rn >= 0 && !nf_value(f, k + 1, d.rn, deep + 1, &b)) return 0;
    b += (uint64_t)d.imm;
    if (d.kind == NF_LOAD) return !f->rd(b, out, 8);
    *out = b; return 1;
}
// The address of an item of a list: base + number * size (MADD, SMADDL, UMADDL) or base + (number << shift) (ADD with a shifted or extended register). 1 with the registers, sh -1 for a size in
// register rs. A plain sum of two registers does not say which one is the list, so it is not one. A list that is null or empty gives a small address that is not 0, so "was computed at" was all
// the line said: LOLLIPOP CHAINSAW RePOP (#388, #6425 and nine more) reads item 3 of a list of 88-byte items that is null
static inline int nf_item(uint32_t w, int r, int *base, int *num, int *rs, int *sh) {
    *num = (int)((w >> 16) & 31); *rs = -1; *sh = -1;
    if ((int)(w & 31) != r) return 0;
    if ((w & 0xffe08000u) == 0x9b000000u || (w & 0xff608000u) == 0x9b200000u) {
        *base = (int)((w >> 10) & 31); *num = (int)((w >> 5) & 31); *rs = (int)((w >> 16) & 31); return *base != 31; }
    *base = (int)((w >> 5) & 31);
    if ((w & 0xffe00000u) == 0x8b000000u) { *sh = (int)((w >> 10) & 63); return *sh > 0 && *base != 31; }
    if ((w & 0xffe00000u) == 0x8b200000u) { *sh = (int)((w >> 10) & 7); return *base != 31; }
    return 0;
}
// The function behind an import stub (ADRP x16; LDR x17, [x16, #]; ...; BR x17), or to itself
static inline uint64_t nf_import(const null_from *f, uint64_t to) {
    uint32_t s[4]; uint64_t v = 0;
    if (f->rd(to, s, sizeof s) || (s[0] & 0x9f00001fu) != 0x90000010u || (s[1] & 0xffc003ffu) != 0xf9400211u || s[3] != 0xd61f0220u) return to;
    return f->rd((uint64_t)nf_writes(s[0], to, 16).imm + (((s[1] >> 10) & 0xfff) << 3), &v, 8) || !v ? to : v;
}
// The line for a fault at address pc (call: pc is the BLR that called a null address). 0: nothing to say
static inline int null_from_text(null_from *f, uint64_t pc, int call, char *out, size_t n) {
    char a[96], c[96]; size_t k = 0; int rn = -1, rm = -1; int64_t imm = 0;
    if (!n) return 0;
    out[0] = 0;
    if (pc < f->at || (pc & 3) || (pc - f->at) / 4 >= (uint64_t)f->n) return 0;
    int at = (int)((pc - f->at) / 4); uint32_t w = f->w[at];
    if (call) { if ((w & 0xfffffc1fu) != 0xd63f0000u) return 0; rn = (int)((w >> 5) & 31); }
    else if (!nf_addr(w, &rn, &imm, &rm)) return 0;
    if (rn == 31) return 0;
#define NF_PUT(...) do { if (k < n) { int w_ = snprintf(out + k, n - k, __VA_ARGS__); k = w_ < 0 ? n : k + (size_t)w_; } } while (0)
    f->name(pc, a, sizeof a);
    if (call) NF_PUT("%s calls the address in x%d (%#llx)", a, rn, (unsigned long long)f->x[rn]);
    else { NF_PUT("%s uses [x%d%+lld", a, rn, (long long)imm); if (rm >= 0) NF_PUT(" + index x%d", rm); NF_PUT("] with x%d=%#llx", rn, (unsigned long long)f->x[rn]); }
    nf_walk(f, at);
    int from = 0, r = rn, far = 0;
    for (int links = 0, hops = 0; links < NF_LINKS && hops < 12; hops++) {
        nf_def d = {0}; int j = nf_find(f, from, r, &d);
        if (j < 0) { NF_PUT("; x%d: not set in the %d instructions before", r, f->np); far = f->np; break; }
        uint64_t p = f->at + (uint64_t)f->path[j] * 4; far = j; f->name(p, a, sizeof a);
        if (d.kind == NF_MOV || (d.kind == NF_ADD && d.rn != 31)) {
            if (d.kind == NF_ADD) NF_PUT("; x%d = x%d%+lld", r, d.rn, (long long)d.imm); else NF_PUT("; x%d = x%d", r, d.rn);
            r = d.rn; from = j + 1; continue; }
        if (d.kind == NF_LOAD) {
            uint64_t b = 0, v = 0; int known = d.rn < 0 || nf_value(f, j + 1, d.rn, 0, &b);
            NF_PUT("; x%d was read at %s from ", r, a);
            if (d.rn == 31) NF_PUT("[sp%+lld]", (long long)d.imm); else if (d.rn >= 0) NF_PUT("[x%d%+lld]", d.rn, (long long)d.imm);
            if (known) { f->name(b + (uint64_t)d.imm, c, sizeof c); NF_PUT("%s%s, which %s now", d.rn >= 0 ? " = " : "", c, f->rd(b + (uint64_t)d.imm, &v, 8) ? "cannot be read" : v ? "is not 0" : "holds 0"); }
            links++; if (d.rn < 0 || d.rn == 31) break;
            r = d.rn; from = j + 1; continue; }
        int ba, nu, rs, sh;
        if (d.kind == NF_OTHER && nf_item(f->w[f->path[j]], r, &ba, &nu, &rs, &sh)) {
            uint64_t v = 0;
            NF_PUT("; x%d = x%d + item x%d", r, ba, nu);
            if (nf_value(f, j + 1, nu, 0, &v)) NF_PUT(" (%llu)", (unsigned long long)v);
            if (sh >= 0) NF_PUT(" of %u bytes", 1u << sh); else if (nf_value(f, j + 1, rs, 0, &v)) NF_PUT(" of %llu bytes", (unsigned long long)v); else NF_PUT(" times x%d", rs);
            NF_PUT(" at %s", a);
            r = ba; from = j + 1; continue; }
        if (d.kind == NF_CALL) {
            uint32_t q = f->w[f->path[j]];
            NF_PUT("; x%d %s the call at %s", r, r ? "was left by" : "is the answer of", a);
            if (q >> 26 == 0x25) { f->name(nf_import(f, p + (uint64_t)(nf_sx(q, 26) * 4)), c, sizeof c); NF_PUT(" to %s", c); } else NF_PUT(" through x%d", (int)((q >> 5) & 31));
        } else if (d.kind == NF_ADR) { f->name((uint64_t)d.imm, c, sizeof c); NF_PUT("; x%d is the address %s", r, c); }
        else NF_PUT("; x%d was computed at %s", r, a);
        break;
    }
    if (f->joined >= 0 && f->joined <= far) NF_PUT(" (a jump also leads into this stretch: another path is possible)");
#undef NF_PUT
    return 1;
}
