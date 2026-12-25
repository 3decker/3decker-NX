// 3DECKER-NX: DM_VK_AHB_ALIAS's account (vka_ahbplan.h) against a model of the guest's pages: which ranges are aliased, no two over one page, a range aliased again after
// it was given back, memory the GPU may still use never freed, every limit, and nothing aliased with the option off or on another driver
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android_mali/vka_ahbplan.h"
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
static uint64_t g_s = 0xda3e39cb94b95bdbull;
static uint32_t rnd(uint32_t n) { g_s ^= g_s << 13; g_s ^= g_s >> 7; g_s ^= g_s << 17; return (uint32_t)(g_s >> 32) % n; }
enum { PG = 4096, NP = 6000, NM = 600 };
typedef struct { int live, busy, freed, kept; uint64_t lo, hi; } mem;   // one buffer: under the guest's address, used by the GPU, freed, kept for good
int main(void) {
    // Off, or not Arm's driver in the copy mode: as before
    for (int want = 0; want < 3; want++) for (int m = 0; m < 16; m++)
        CK(vkah_applies(want, m & 1, m >> 1 & 1, m >> 2 & 1, m >> 3 & 1) == (want > 0 && m == 9));
    CK(vkah_sound(16, 16, 16, 1, 1, 1) && !vkah_sound(16, 15, 16, 1, 1, 1) && !vkah_sound(16, 16, 15, 1, 1, 1) && !vkah_sound(16, 16, 16, 0, 1, 1) && !vkah_sound(16, 16, 16, 1, 0, 1) && !vkah_sound(0, 0, 0, 1, 1, 1) && !vkah_sound(16, -1, -1, 1, 1, 1));
    CK(!vkah_sound(16, 16, 16, 1, 1, 0));   // the kernel cannot read it: not used
    CK(vkah_room(1024) == 64 && vkah_room(4096) == 256 && vkah_room(32768) == VKAH_MAX && vkah_room(~0ull) == VKAH_MAX && vkah_room(0) == 0);
    static vkah_t t; uint64_t B = 0x4000000000ull;
    CK(vkah_ask(&t, B, B + (1 << 20), PG, 0, 0) == VKAH_OFF);
    t.on = 1; t.max = 2;
    CK(vkah_ask(&t, B, B + VKAH_MIN - PG, PG, 0, 0) == VKAH_SMALL && vkah_ask(&t, B, B, PG, 0, 0) == VKAH_SMALL && vkah_ask(&t, B, B + VKAH_MIN, PG, 0, 0) == VKAH_OK);
    CK(vkah_ask(&t, B, B + (1ull << 32), PG, 0, 0) == VKAH_BIG && vkah_ask(&t, B, B + (1ull << 32) - PG, PG, 0, 0) == VKAH_OK);
    CK(vkah_ask(&t, B + 1, B + 1 + (1 << 20), PG, 0, 0) == VKAH_ALIGN && vkah_ask(&t, B + PG, B + PG + (1 << 20), 16384, 0, 0) == VKAH_ALIGN);
    CK(vkah_ask(&t, B, B + (1 << 20), PG, 39321, 65530) == VKAH_MAPS && vkah_ask(&t, B, B + (1 << 20), PG, 39000, 65530) == VKAH_OK && vkah_ask(&t, B, B + (1 << 20), PG, -1, 0) == VKAH_OK);
    vkah_add(&t, B, B + (1 << 20)); vkah_add(&t, B + (4 << 20), B + (5 << 20));
    CK(vkah_ask(&t, B + (2 << 20), B + (3 << 20), PG, 0, 0) == VKAH_FULL);
    t.max = 3; CK(vkah_ask(&t, B + (2 << 20), B + (3 << 20), PG, 0, 0) == VKAH_OK);
    t.fails = VKAH_FAILS; CK(vkah_ask(&t, B + (2 << 20), B + (3 << 20), PG, 0, 0) == VKAH_STOPPED);
    // Random places and give-backs, the GPU busy with some, against the owner of each page
    static short own[NP]; static mem m[200000]; long made = 0, over = 0, full = 0, kept = 0, again = 0; static uint8_t was[NP];
    memset(&t, 0, sizeof t); t.on = 1; t.max = 12; memset(own, 0, sizeof own); static int at[NM]; int nm = 0, na = 0; uint64_t bytes = 0, keptb = 0;
    memset(own, 0xff, sizeof own);
    for (int step = 0; step < 150000; step++) {
        if (rnd(2)) {
            uint32_t p = rnd(NP - 64), k = 1 + rnd(63); uint64_t lo = B + (uint64_t)p * PG, hi = lo + (uint64_t)k * PG; int hit = 0;
            for (uint32_t i = p; i < p + k; i++) hit |= own[i] >= 0;
            int a = vkah_ask(&t, lo, hi, PG, 0, 0), want = k < 16 ? VKAH_SMALL : na >= 12 ? VKAH_FULL : hit ? VKAH_OVER : VKAH_OK;
            CK(a == want); over += a == VKAH_OVER; full += a == VKAH_FULL;
            if (a) continue;
            vkah_add(&t, lo, hi); int s = 0; while (s < NM && at[s]) s++; CK(s < NM);
            m[nm] = (mem){1, 0, 0, 0, lo, hi}; at[s] = nm + 1; nm++; na++; made++; bytes += hi - lo;
            for (uint32_t i = p; i < p + k; i++) { own[i] = (short)s; again += was[i]; was[i] = 1; }
        } else if (na) {
            int s = (int)rnd(NM); while (!at[s]) s = (s + 1) % NM;
            mem *x = &m[at[s] - 1]; x->busy = !rnd(5);
            CK(!vkah_end(&t, x->lo, x->hi - PG, 1) && !vkah_end(&t, x->lo + PG, x->hi, 1));   // part of one is not one: nothing changes
            int f = vkah_end(&t, x->lo, x->hi, !x->busy); CK(f == !x->busy);
            x->live = 0; x->freed = f; x->kept = !f; if (!f) { kept++; keptb += x->hi - x->lo; }
            CK(!vkah_end(&t, x->lo, x->hi, 1));   // never freed twice
            for (uint64_t i = (x->lo - B) / PG; i < (x->hi - B) / PG; i++) { CK(own[i] == s); own[i] = -1; }
            at[s] = 0; na--; bytes -= x->hi - x->lo;
        }
        CK(t.n == na && t.bytes == bytes && t.kept_bytes == keptb && t.made == (uint64_t)made);
        for (int i = 1; i < t.n; i++) CK(t.r[i - 1].hi <= t.r[i].lo);
    }
    for (int i = 0; i < nm; i++) CK(m[i].live + m[i].freed + m[i].kept == 1 && !(m[i].freed && m[i].busy));
    CK(over > 100 && full > 100 && kept > 100 && again > 1000);
    for (int i = 0; i <= VKAH_STOPPED; i++) CK(strcmp(vkah_why(i), "?"));
    printf("t_android_mali_ahbplan: ok (%ld aliased, %ld refused over another, %ld refused as full, %ld kept for the GPU)\n", made, over, full, kept);
    return 0;
}
