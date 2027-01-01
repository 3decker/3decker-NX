// 3DECKER-NX: corrections of a CryEngine game's own code, made as main is loaded (DM_CRYENGINE_FIX=1, a profile option): the same code in the rewriter would be in the rewrite key, and
// every player of these games would prepare again. The changed words jump to a page of their own behind the image (loader.c guest_fix_reserve), which holds the added code. From ibuhs's
// CrysisRemasterediOS, Crysis2RemasterediOS and Crysis3RemasterediOS (MIT, NOTICE), where the rewriter writes it (lock_release.py). Plain C, no host state (dm/host/tests/t_guest_fix.c)
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// One main build. fns, stores: how many functions take a lock and how many stores of zero they hold in the console's main, as ibuhs counted them; 0: not known. They are for the log: a
// barrier only takes outcomes away, so a count that differs (the rewriter moved a word, a mod) is no reason to leave the locks as they are.
// The rest are places in this build alone, 0 for none: gfix_stream's and gfix_ends'
typedef struct { const char *build; unsigned fns, stores; uint32_t stream, wait_event, sleep_thread, end, end_call[2]; } gfix_row;
static const gfix_row k_gfix[] = {
    { "45ce2b6625a3577162a1015d9f358ab6", 228, 774, 0x2620a1c, 0x2a137e0, 0x2a13060, 0x265cb0, { 0x751088, 0x7510dc } },   // Crysis Remastered 1.8.0
    { "b3967105033acc08a1860971b3a914b2", 428, 393, 0x2bd3720, 0x2fed880, 0x2fed2f0, 0x43eae0, { 0xd07690, 0xd076f4 } },   // Crysis 2 Remastered 1.3.0
    { "53ea0196a4aeb260900e812de7fb0121", 0, 0, 0, 0, 0, 0, { 0, 0 } },       // Crysis 3 Remastered 1.3.0 (ibuhs has 1.2.0: 132 and 341)
};
enum { GFIX_SIZE = 0x8000, GFIX_CODE = 0x100 };   // the first GFIX_CODE bytes: the places' code; the rest: the locks' (2,700 stores)
typedef struct { unsigned fns, stores; int stream, ends; const char *why; } gfix_out;   // why: what kept the locks as they are, or NULL; stream, ends: 1 changed, -1 other code there, 0 not this build's

static const gfix_row *gfix_find(const char *build) {
    for (unsigned i = 0; i < sizeof k_gfix / sizeof *k_gfix; i++) if (!strcmp(k_gfix[i].build, build)) return &k_gfix[i];
    return NULL;
}
static uint32_t gfix_w(const uint8_t *b, uint64_t o) { uint32_t w; memcpy(&w, b + o, 4); return w; }
static int gfix_reach(int64_t from, int64_t to) { int64_t d = to - from; return !(d & 3) && d >= -(INT64_C(1) << 27) && d < (INT64_C(1) << 27); }
static uint32_t gfix_b(int64_t from, int64_t to) { return 0x14000000u | ((uint32_t)((to - from) >> 2) & 0x3FFFFFFu); }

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
static unsigned gfix_locks(uint8_t *b, uint64_t text_end, uint64_t image, int64_t area, unsigned room, gfix_out *out) {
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
    for (unsigned i = 0; i < k; i++) { int64_t at = area + 12ll * i; if (!gfix_reach(site[i], at) || !gfix_reach(at + 8, site[i] + 4)) { out->why = "the added code is out of a jump's reach"; goto end; } }
    for (unsigned i = 0; i < k; i++) {
        int64_t at = area + 12ll * i; uint32_t w[3] = { 0xD5033BBF, gfix_w(b, site[i]), gfix_b(at + 8, site[i] + 4ll) }, j = gfix_b(site[i], at);   // dmb ish; the store; back
        memcpy(b + at, w, 12); memcpy(b + site[i], &j, 4);
    }
    out->stores = k; used = 12 * k;
end: free(s); free(site); return used;
}

static uint32_t gfix_beq(int64_t from, int64_t to) { return 0x54000000u | ((uint32_t)((to - from) >> 2) & 0x7FFFFu) << 5; }
// An import's stub in main (adrp x16; ldr x17, [x16, #n]; add x16, x16, #n; br x17)
static int gfix_is_stub(const uint8_t *b, uint64_t text_end, uint32_t o) {
    return o && o + 16ull <= text_end && (gfix_w(b, o) & 0x9F00001F) == 0x90000010 && (gfix_w(b, o + 4) & 0xFFC003FF) == 0xF9400211 && (gfix_w(b, o + 8) & 0xFFC003FF) == 0x91000210
        && gfix_w(b, o + 12) == 0xD61F0220;
}
// Is the word at site the bl to want?
static int gfix_calls(const uint8_t *b, uint64_t text_end, uint32_t site, uint32_t want) { return site + 4ull <= text_end && gfix_w(b, site) == (gfix_b(site, want) | 0x80000000u); }
static void gfix_call(uint8_t *b, uint32_t site, int64_t at) { uint32_t j = gfix_b(site, at) | 0x80000000u; memcpy(b + site, &j, 4); }

// The loading screen that stays for good. CryEngine's file threads stop taking requests while more than sys_streaming_memory_budget (10 MB) of read data waits to be unpacked: the thread
// puts the request back on its list and sleeps on its event. Nothing wakes it when that memory is free again, only the next request does, and a main thread that waits for one of the
// requests on the list sends no other. With requests on its list (x19 + 0x198 / 0x1a0) the thread now sleeps 5 ms and looks again; with an empty list it waits for the event as before.
// ibuhs saw 4 of 6 level changes of Crysis Remastered stay on the loading screen, and none of 9 with this; Crysis 2 Remastered has the same code, and its hang was not seen
static int gfix_stream(const gfix_row *r, uint8_t *b, uint64_t text_end, int64_t at) {
    if (!r->stream) return 0;
    if (!gfix_is_stub(b, text_end, r->wait_event) || !gfix_is_stub(b, text_end, r->sleep_thread) || !gfix_calls(b, text_end, r->stream, r->wait_event)
        || !gfix_reach(r->stream, at) || !gfix_reach(at + 20, r->sleep_thread) || !gfix_reach(at + 24, r->wait_event)) return -1;
    uint32_t w[7] = { 0xA959A668, 0xEB09011F, gfix_beq(at + 8, at + 24),                            // ldp x8, x9, [x19, #0x198]; cmp x8, x9 (both dead here); b.eq the event
                      0xD2896800, 0xF2A00980, gfix_b(at + 20, r->sleep_thread),                     // x0 = 5,000,000 ns; SleepThread, which returns behind the site
                      gfix_b(at + 24, r->wait_event) };
    memcpy(b + at, w, sizeof w); gfix_call(b, r->stream, at); return 1;
}

// The black picture at a level change that stays for good. A CryThread's end takes the lock of the list of ended threads and destroys the threads on it, waiting for each while it holds the
// lock. A thread that deletes itself runs that function twice: in its destructor, which puts it on the list, and again from its entry function. When another thread ends between the two,
// it waits for the first with the lock the first needs. The second run has nothing to do (the thread's ID at +0x48 is -1 since the first), so the entry functions now leave it out.
// ibuhs saw it once in about 30 level changes of Crysis 2 Remastered; Crysis Remastered has the same code
static int gfix_ends(const gfix_row *r, uint8_t *b, uint64_t text_end, int64_t at) {
    if (!r->end) return 0;
    for (int i = 0; i < 2; i++) if (!gfix_calls(b, text_end, r->end_call[i], r->end) || !gfix_reach(r->end_call[i], at)) return -1;
    if (!gfix_reach(at + 12, r->end)) return -1;
    uint32_t w[5] = { 0xF9402408, 0xB100051F, gfix_beq(at + 8, at + 16), gfix_b(at + 12, r->end), 0xD65F03C0 };   // ldr x8, [x0, #0x48]; cmn x8, #1; b.eq the ret; the function, which returns behind the site
    memcpy(b + at, w, sizeof w); for (int i = 0; i < 2; i++) gfix_call(b, r->end_call[i], at);
    return 1;
}

// main's code [base, base + text_end) and its image (MOD0, the unwind table), still writable; area: the GFIX_SIZE bytes for the added code, from base (behind the image, or before the base) → 1: something was changed
static int gfix_apply(const gfix_row *r, uint8_t *base, uint64_t text_end, uint64_t image, int64_t area, gfix_out *out) {
    memset(out, 0, sizeof *out);
    int n = gfix_locks(base, text_end, image, area + GFIX_CODE, GFIX_SIZE - GFIX_CODE, out) != 0;
    out->stream = gfix_stream(r, base, text_end, area);
    out->ends = gfix_ends(r, base, text_end, area + 0x40);
    return n || out->stream > 0 || out->ends > 0;
}
