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
    CHECK(!gfix_reach(0, 1u << 27) && gfix_reach(0, (1u << 27) - 4) && gfix_reach(1u << 27, 0), "a jump's reach");
#ifdef __aarch64__   // run: takes the lock at x0, clears it and a field behind it, and returns
    fresh(); f = FN(0xaa0003f6, 0x52800028, LDXR | 0x8000, CBNZ, STXR | 0x8000, 0x35ffffa9, FIELD, ZERO, RET);
    CHECK(apply() == 1 && o.stores == 2, "the function to run"); __builtin___clear_cache((char *)t, (char *)t + IMAGE + GFIX_SIZE);
    uint32_t v[5] = { 0, 1, 2, 3, 4 }; register long x0 __asm__("x0") = (long)v; register long x16 __asm__("x16") = (long)(t + f);
    __asm__ volatile("blr x16" : "+r"(x0), "+r"(x16) :: "x8", "x9", "x22", "x30", "memory", "cc");
    CHECK(v[0] == 0 && v[1] == 1 && v[3] == 3 && v[4] == 0, "the stores still happen, and only they");
#endif
}

int main(void) {
    CHECK(gfix_find("45ce2b6625a3577162a1015d9f358ab6") == &k_gfix[0] && !gfix_find("") && !gfix_find("45ce"), "only the builds of the table");
    locks();
    puts("ok"); return 0;
}
