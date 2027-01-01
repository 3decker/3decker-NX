// dm/host/guest_fix.h on a made-up main (functions, MOD0, an unwind table): which stores get a barrier, that nothing else changes, and the added code run on ARM64. No game file is read
#include "../guest_fix.h"
#include <stdio.h>
#include <sys/mman.h>
#define CHECK(c, what) do { if (!(c)) { printf("FAIL %s (line %d)\n", what, __LINE__); exit(1); } } while (0)
enum { TEXT = 0x3000, MOD0 = 0x3000, EH = 0x3100, IMAGE = 0x4000, NOP = 0xd503201f, RET = (int)0xd65f03c0 };
enum { LDXR = (int)0x885f7ec9, STXR = (int)0x88097ec8, CBNZ = 0x35000049, AGAIN = 0x35ffffa9, ZERO = (int)0xb90002df, FIELD = (int)0xb90012df };   // ldxr w9,[x22]; stxr w9,w8,[x22]; cbnz w9,+8; cbnz w9,-12; str wzr,[x22]; str wzr,[x22,#0x10]
static uint8_t *t; static uint32_t at, n_fn;
static void w32(uint64_t o, uint32_t v) { memcpy(t + o, &v, 4); }
static void fresh(void) {
    if (!t) { t = mmap(NULL, IMAGE + GFIX_SIZE, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); CHECK(t != MAP_FAILED, "mmap"); }
    memset(t, 0, IMAGE + GFIX_SIZE); at = 0x100; n_fn = 0;
    w32(4, MOD0); memcpy(t + MOD0, "MOD0", 4); w32(MOD0 + 16, EH - MOD0); t[EH] = 1; t[EH + 1] = 0x1b; t[EH + 2] = 3; t[EH + 3] = 0x3b;
}
static uint32_t fn(const uint32_t *w, int n) { uint32_t a = at; w32(EH + 12 + 8 * n_fn++, a - EH); w32(EH + 8, n_fn); for (int i = 0; i < n; i++, at += 4) w32(at, w[i]); return a; }
#define FN(...) fn((const uint32_t[]){ __VA_ARGS__ }, sizeof (uint32_t[]){ __VA_ARGS__ } / 4)
static gfix_out o; static uint8_t was[IMAGE];
static int apply(void) { memcpy(was, t, IMAGE); return gfix_apply(&k_gfix[0], t, TEXT, IMAGE, IMAGE, &o); }
static int changed(void) { int n = 0; for (int i = 0; i < IMAGE; i += 4) n += memcmp(t + i, was + i, 4) != 0; return n; }
static int barrier(uint32_t site, uint32_t word) {   // the site jumps to dmb ish, its own word and a jump back
    uint32_t j = gfix_w(t, site); if (j >> 26 != 5) return 0;
    uint64_t to = site + 4ull * (j & 0x3FFFFFF);
    return to >= IMAGE && gfix_w(t, to) == 0xD5033BBF && gfix_w(t, to + 4) == word && gfix_w(t, to + 8) == gfix_b(to + 8, site + 4);
}

static void locks(void) {
    fresh(); FN(NOP, ZERO, RET); uint32_t f = FN(LDXR, CBNZ, STXR, AGAIN, ZERO, FIELD, RET); FN(ZERO, RET);
    CHECK(apply() == 1 && !o.why && o.fns == 1 && o.stores == 2 && changed() == 2, "only the stores of the function that takes a lock");
    CHECK(barrier(f + 16, ZERO) && barrier(f + 20, FIELD), "a barrier before each");
    fresh(); f = FN(LDXR | 0x8000, CBNZ, STXR | 0x8000, AGAIN, ZERO, RET);
    CHECK(apply() == 1 && o.stores == 1 && barrier(f + 16, ZERO), "the ordered pair the rewriter makes is the same");
    fresh(); f = FN(LDXR, 0x7100013f, 0x54000061, STXR, ZERO, RET); uint32_t g = FN(LDXR, 0x6b1f013f, 0x54000061, STXR, ZERO, RET), h = FN(LDXR, 0x880a7ec8, 0x35ffffca, ZERO, RET);
    CHECK(apply() == 1 && o.fns == 3 && o.stores == 3 && barrier(f + 16, ZERO) && barrier(g + 16, ZERO) && barrier(h + 12, ZERO), "a compare with 0, with a register, and a swap");
    fresh(); FN(LDXR, 0x11000529, 0x880a7ec9, 0x35ffffaa, ZERO, RET);
    CHECK(apply() == 0 && !o.why && !o.fns && !changed(), "a counter is no lock");
    fresh(); FN(LDXR, CBNZ, STXR, AGAIN, 0xb90003ff, 0xb900025f, 0xb90002c8, 0xf90002df, 0x390002df, RET);
    CHECK(apply() == 0 && o.fns == 1 && !changed(), "the stack, x18, a register, 64 bits and a byte are left alone");
    fresh(); f = FN(LDXR, CBNZ, STXR, AGAIN, ZERO, RET); t[EH + 3] = 0x1b;
    CHECK(apply() == 0 && o.why && !changed(), "an unwind table of another form: nothing is written");
    fresh(); { uint32_t big[2900] = { LDXR, CBNZ, STXR, AGAIN }; for (int i = 4; i < 2900; i++) big[i] = ZERO; fn(big, 2900); }
    CHECK(apply() == 0 && o.why && !changed(), "no room for all: nothing is written");
    static uint8_t two[GFIX_SIZE + IMAGE]; fresh(); f = FN(LDXR, CBNZ, STXR, AGAIN, ZERO, RET); memcpy(two + GFIX_SIZE, t, IMAGE);   // the added code before the base
    CHECK(gfix_apply(&k_gfix[2], two + GFIX_SIZE, TEXT, IMAGE, -GFIX_SIZE, &o) == 1 && o.stores == 1 && gfix_w(two + GFIX_SIZE, f + 16) == gfix_b(f + 16, GFIX_CODE - GFIX_SIZE)
          && gfix_w(two, GFIX_CODE) == 0xD5033BBF && gfix_w(two, GFIX_CODE + 8) == gfix_b(GFIX_CODE + 8 - GFIX_SIZE, f + 20), "added code before the base");
    CHECK(!gfix_reach(0, 1u << 27) && gfix_reach(0, (1u << 27) - 4) && gfix_reach(1u << 27, 0), "a jump's reach");
#ifdef __aarch64__   // run: takes the lock at x0, clears it and a field behind it, and returns
    fresh(); f = FN(0xaa0003f6, 0x52800028, LDXR | 0x8000, CBNZ, STXR | 0x8000, 0x35ffffa9, FIELD, ZERO, RET);
    CHECK(apply() == 1 && o.stores == 2, "the function to run"); __builtin___clear_cache((char *)t, (char *)t + IMAGE + GFIX_SIZE);
    uint32_t v[5] = { 0, 1, 2, 3, 4 }; register long x0 __asm__("x0") = (long)v; register long x16 __asm__("x16") = (long)(t + f);
    __asm__ volatile("blr x16" : "+r"(x0), "+r"(x16) :: "x8", "x9", "x22", "x30", "memory", "cc");
    CHECK(v[0] == 0 && v[1] == 1 && v[3] == 3 && v[4] == 0, "the stores still happen, and only they");
#endif
}

enum { STUB_WAIT = 0x40, STUB_SLEEP = 0x60 };
static void stub(uint32_t a) { w32(a, 0x90000010); w32(a + 4, 0xF9400211); w32(a + 8, 0x91000210); w32(a + 12, 0xD61F0220); }   // adrp x16; ldr x17, [x16]; add x16, x16, #0; br x17
#ifdef __aarch64__
// Runs the function at f (x0 its argument). The two imports become code that notes the call in x20 (1 the event, 2 the sleep) and its x0 in x21
static void go(uint32_t f, void *arg, long *which, long *val) {
    w32(STUB_WAIT, 0xD2800034); w32(STUB_WAIT + 4, 0xAA0003F5); w32(STUB_WAIT + 8, 0xD65F03C0);    // mov x20, #1; mov x21, x0; ret
    w32(STUB_SLEEP, 0xD2800054); w32(STUB_SLEEP + 4, 0xAA0003F5); w32(STUB_SLEEP + 8, 0xD65F03C0);
    __builtin___clear_cache((char *)t, (char *)t + IMAGE + GFIX_SIZE);
    register long x0 __asm__("x0") = (long)arg; register long x16 __asm__("x16") = (long)(t + f); register long x20 __asm__("x20") = 0; register long x21 __asm__("x21") = 0;
    __asm__ volatile("blr x16" : "+r"(x0), "+r"(x16), "+r"(x20), "+r"(x21) :: "x1", "x2", "x8", "x9", "x17", "x19", "x22", "x30", "memory", "cc");
    *which = x20; *val = x21;
}
#endif
static void stream(void) {
    gfix_row r = k_gfix[0]; r.wait_event = STUB_WAIT; r.sleep_thread = STUB_SLEEP; r.end = 0;
    for (int k = 0; k < 4; k++) {
        fresh(); stub(STUB_WAIT); stub(STUB_SLEEP);
        uint32_t f = FN(0xAA1E03F6, 0xAA0003F3, 0x9108B000, NOP, 0xAA1603FE, RET); r.stream = f + 12;   // mov x22, x30; mov x19, x0; add x0, x0, #0x22c; the call; mov x30, x22; ret
        w32(r.stream, gfix_b(r.stream, k == 2 ? STUB_SLEEP : STUB_WAIT) | 0x80000000u); if (k == 1) w32(STUB_SLEEP + 12, NOP);
        memcpy(was, t, IMAGE); int n = gfix_apply(k == 3 ? &k_gfix[2] : &r, t, TEXT, IMAGE, IMAGE, &o);
        if (k) { CHECK(n == 0 && o.stream == (k == 3 ? 0 : -1) && !changed(), "no import's stub, another call, or a build without the place: nothing is written"); continue; }
        CHECK(n == 1 && o.stream == 1 && changed() == 1 && !o.stores, "one word of main changes");
#ifdef __aarch64__
        uint64_t th[0x40] = {0}; long which, val; th[0x198 / 8] = th[0x1a0 / 8] = 0x735b50d5c0;
        go(f, th, &which, &val); CHECK(which == 1 && val == (long)th + 0x22c, "an empty list: waits for the event");
        th[0x1a0 / 8] += 8; go(f, th, &which, &val); CHECK(which == 2 && val == 5000000, "a request on the list: sleeps 5 ms");
#endif
    }
}

static void ends(void) {
    gfix_row r = k_gfix[0]; r.stream = 0;
    for (int k = 0; k < 3; k++) {
        fresh(); uint32_t e = FN(0xD2800074, 0xAA0003F5, RET), f[2];   // the end: mov x20, #3; mov x21, x0; ret
        for (int i = 0; i < 2; i++) { f[i] = FN(0xAA1E03F6, NOP, 0xAA1603FE, RET); r.end_call[i] = f[i] + 4; w32(f[i] + 4, gfix_b(f[i] + 4, k == 1 && i ? f[0] : e) | 0x80000000u); }
        r.end = e; memcpy(was, t, IMAGE); int n = gfix_apply(k == 2 ? &k_gfix[2] : &r, t, TEXT, IMAGE, IMAGE, &o);
        if (k) { CHECK(n == 0 && o.ends == (k == 2 ? 0 : -1) && !changed(), "one call that is another, or a build without the places: nothing is written"); continue; }
        CHECK(n == 1 && o.ends == 1 && !o.stream && changed() == 2, "the two calls change");
#ifdef __aarch64__
        for (int i = 0; i < 2; i++) { int64_t th[16] = {0}; long which, val;
            th[9] = 0x1025; go(f[i], th, &which, &val); CHECK(which == 3 && val == (long)th, "a running thread ends as before");
            th[9] = -1; go(f[i], th, &which, &val); CHECK(which == 0, "a thread on the list is left alone"); }
#endif
    }
}

int main(void) {
    CHECK(gfix_find("45ce2b6625a3577162a1015d9f358ab6") == &k_gfix[0] && !gfix_find("") && !gfix_find("45ce"), "only the builds of the table");
    locks(); stream(); ends();
    puts("ok"); return 0;
}
