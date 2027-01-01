// 3DECKER-NX: corrections of a CryEngine game's own code, made as main is loaded (DM_CRYENGINE_FIX=1, a profile option): the same code in the rewriter would be in the rewrite key, and
// every player of these games would prepare again. The changed words jump to a page of their own behind the image (loader.c guest_fix_reserve), which holds the added code. From ibuhs's
// CrysisRemasterediOS, Crysis2RemasterediOS and Crysis3RemasterediOS (MIT, NOTICE), where the rewriter writes it (lock_release.py). Plain C, no host state (dm/host/tests/t_guest_fix.c)
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// One main build. fns, stores: how many functions take a lock and how many stores of zero they hold in the console's main, as ibuhs counted them; 0: not known. They are for the log: a
// barrier only takes outcomes away, so a count that differs (the rewriter moved a word, a mod) is no reason to leave the locks as they are
typedef struct { const char *build; unsigned fns, stores; } gfix_row;
static const gfix_row k_gfix[] = {
    { "45ce2b6625a3577162a1015d9f358ab6", 228, 774 },   // Crysis Remastered 1.8.0
    { "b3967105033acc08a1860971b3a914b2", 428, 393 },   // Crysis 2 Remastered 1.3.0
    { "53ea0196a4aeb260900e812de7fb0121", 0, 0 },       // Crysis 3 Remastered 1.3.0 (ibuhs has 1.2.0: 132 and 341)
};
enum { GFIX_SIZE = 0x8000 };   // room for 2,700 stores
typedef struct { unsigned fns, stores; const char *why; } gfix_out;   // why: what was left alone, or NULL

static const gfix_row *gfix_find(const char *build) {
    for (unsigned i = 0; i < sizeof k_gfix / sizeof *k_gfix; i++) if (!strcmp(k_gfix[i].build, build)) return &k_gfix[i];
    return NULL;
}
static uint32_t gfix_w(const uint8_t *b, uint64_t o) { uint32_t w; memcpy(&w, b + o, 4); return w; }
static int gfix_reach(uint64_t from, uint64_t to) { int64_t d = (int64_t)(to - from); return !(d & 3) && d >= -(INT64_C(1) << 27) && d < (INT64_C(1) << 27); }
static uint32_t gfix_b(uint64_t from, uint64_t to) { return 0x14000000u | ((uint32_t)((int64_t)(to - from) >> 2) & 0x3FFFFFFu); }

// The starts of main's functions, from its .eh_frame_hdr (as patch_nso.py reads them: 32-bit entries relative to the table). → how many, sorted, in *out (free it), 0 when it has another form
static int gfix_cmp(const void *a, const void *b) { uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b; return x < y ? -1 : x > y; }
static unsigned gfix_starts(const uint8_t *b, uint64_t text_end, uint64_t image, uint32_t **out) {
    *out = NULL;
    uint64_t m0 = image >= 8 ? gfix_w(b, 4) : image; if (m0 > image || image - m0 < 0x1c || memcmp(b + m0, "MOD0", 4)) return 0;
    uint64_t eh = m0 + (uint64_t)(int64_t)(int32_t)gfix_w(b, m0 + 16); if (eh > image || image - eh < 12) return 0;
    if (b[eh] != 1 || (b[eh + 1] & 0xF) != 0xB || b[eh + 2] != 3 || b[eh + 3] != 0x3B) return 0;   // pointer sdata4, count udata4, table sdata4 from the header
    uint32_t n = gfix_w(b, eh + 8), k = 0; if (!n || n > (image - eh - 12) / 8) return 0;
    uint32_t *s = malloc(n * sizeof *s); if (!s) return 0;
    for (uint32_t i = 0; i < n; i++) { uint64_t a = eh + (uint64_t)(int64_t)(int32_t)gfix_w(b, eh + 12 + 8 * (uint64_t)i); if (a < text_end && !(a & 3)) s[k++] = (uint32_t)a; }
    qsort(s, k, sizeof *s, gfix_cmp);
    *out = s; return k;
}

// Is the word at o a 32-bit exclusive load whose value is tested before a store exclusive of the same address, or swapped with another? A lock is taken like that; a counter is not
// (bit 15, the ordering the rewriter adds, does not matter)
static int gfix_takes(const uint8_t *t, uint64_t o, uint64_t text_end) {
    uint32_t w[4] = {0}; for (int i = 0; i < 4 && o + 4 * i + 4 <= text_end; i++) w[i] = gfix_w(t, o + 4 * i);
    if ((w[0] & 0xFFFF7C00) != 0x885F7C00) return 0;
    uint32_t rt = w[0] & 31, rn = w[0] >> 5 & 31;
#define GFIX_STX(x) (((x) & 0xFFE07C00) == 0x88007C00 && ((x) >> 5 & 31) == rn)
    if ((w[1] & 0xFF00001F) == (0x35000000 | rt)) return GFIX_STX(w[2]);   // cbnz wT
    if (((w[1] & 0xFF20FC1F) == 0x6B00001F && (rt == (w[1] >> 5 & 31) || rt == (w[1] >> 16 & 31))) || (w[1] & 0xFF0003FF) == (0x7100001F | rt << 5))
        return (w[2] & 0xFF00001F) == 0x54000001 && GFIX_STX(w[3]);        // cmp wT; b.ne
    return GFIX_STX(w[1]) && (w[1] & 31) != rt;                            // a swap
#undef GFIX_STX
}

// The locks. CryEngine takes a lock with an exclusive pair and releases it with a plain `str wzr, [lock]`. Armv8 lets another core see that store before the ones the lock protects: the
// console's Cortex-A57 did not show it, Apple's cores did (the small-block allocator gave one block to two threads within two seconds, and a game closed), and a phone's may. Every plain
// 32-bit store of zero in a function that takes such a lock runs behind `dmb ish` at area. Not only the releases: which store is one cannot be told for every lock. Not covered: a lock
// released in another function than the one that takes it, and one released by a store of a register. All or nothing. → bytes of the area used
static unsigned gfix_locks(uint8_t *b, uint64_t text_end, uint64_t image, uint64_t area, unsigned room, gfix_out *out) {
    uint32_t *s, *site = NULL; unsigned n = gfix_starts(b, text_end, image, &s), k = 0, cap = room / 12, used = 0; uint64_t done = 0;
    if (!n) { free(s); out->why = "main's list of functions could not be read"; return 0; }
    if (!(site = malloc((cap + 1) * sizeof *site))) { free(s); out->why = "out of memory"; return 0; }
    for (uint64_t o = 0; o + 4 <= text_end; o += 4) {
        if (o < done || (gfix_w(b, o) & 0xFFFF7C00) != 0x885F7C00 || !gfix_takes(b, o, text_end)) continue;
        unsigned lo = 0, hi = n; while (lo < hi) { unsigned m = (lo + hi) / 2; if (s[m] <= o) lo = m + 1; else hi = m; }
        if (!lo) continue;
        uint64_t end = lo < n ? s[lo] : text_end; out->fns++; done = end;
        for (uint64_t q = s[lo - 1]; q + 4 <= end; q += 4) {
            uint32_t w = gfix_w(b, q), rn = w >> 5 & 31;
            if ((w & 0xFFC0001F) != 0xB900001F || rn == 18 || rn == 31) continue;   // str wzr,[xN,#n]; not on the stack, and x18's are the rewriter's
            if (k >= cap) { out->why = "more stores than there is room for"; goto end; }
            site[k++] = (uint32_t)q;
        }
    }
    for (unsigned i = 0; i < k; i++) { uint64_t at = area + 12ull * i; if (!gfix_reach(site[i], at) || !gfix_reach(at + 8, site[i] + 4)) { out->why = "the added code is out of a jump's reach"; goto end; } }
    for (unsigned i = 0; i < k; i++) {
        uint64_t at = area + 12ull * i; uint32_t w[3] = { 0xD5033BBF, gfix_w(b, site[i]), gfix_b(at + 8, site[i] + 4ull) }, j = gfix_b(site[i], at);   // dmb ish; the store; back
        memcpy(b + at, w, 12); memcpy(b + site[i], &j, 4);
    }
    out->stores = k; used = 12 * k;
end: free(s); free(site); return used;
}

// main's code [base, base + text_end) and its image (MOD0, the unwind table), still writable; area: the GFIX_SIZE bytes behind it, from base. → 1: something was changed
static int gfix_apply(const gfix_row *r, uint8_t *base, uint64_t text_end, uint64_t image, uint64_t area, gfix_out *out) {
    memset(out, 0, sizeof *out); (void)r;
    return gfix_locks(base, text_end, image, area, GFIX_SIZE, out) != 0;
}
