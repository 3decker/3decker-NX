// 3DECKER-NX: the prewarm records' compile costs and the costliest-first order (dm/gfx/vk_android/vka_pwcost.h)
#include <stdio.h>
#include "../../gfx/vk_android/vka_pwcost.h"

static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, what); } } while (0)
static int keep_even(uint64_t h) { return !(h & 1); }

int main(void) {
    pwc_tab t = {0}, u = {0}, v = {0};
    CHECK(!pwc_find(&t, 5) && !pwc_note(&t, 0, 9000000, 1), "empty table, no hash");
    CHECK(pwc_note(&t, 5, 900000000ull, 0) && pwc_find(&t, 5)->e.peak_ms == 900 && !pwc_find(&t, 5)->e.sessions, "made ahead: the cost alone");
    CHECK(!pwc_note(&t, 5, 2000000, 0) && pwc_find(&t, 5)->e.peak_ms == 900, "a later cache hit keeps the longest");
    CHECK(pwc_note(&t, 5, 0, 1) && !pwc_note(&t, 5, 0, 1) && pwc_find(&t, 5)->e.sessions == 1, "used: once a run");
    for (uint64_t h = 6; h < 4000; h++) pwc_note(&t, h * 1024, h * 1000000, 1);   // (colliding low bits)
    int ok = 1; for (uint64_t h = 6; h < 4000; h++) { pwc_slot *s = pwc_find(&t, h * 1024); ok &= s && s->e.peak_ms == h; }
    CHECK(ok && t.n == 3995, "every entry found after growing");

    size_t len = 0; void *d = pwc_format(&t, 77, NULL, &len);
    CHECK(d && !pwc_parse(d, len, 77, &u) && u.n == t.n && pwc_find(&u, 5)->e.peak_ms == 900 && !pwc_find(&u, 5)->used, "written and read back; a new run counts again");
    CHECK(pwc_note(&u, 5, 0, 1) && pwc_find(&u, 5)->e.sessions == 2, "the second run");
    CHECK(pwc_parse(d, len, 78, &v) && pwc_parse(d, len - 1, 77, &v) && pwc_parse(d, 4, 77, &v) && pwc_parse(d, len - sizeof(pwc_ent), 77, &v), "another layout, cut files");
    uint32_t big = 0xffffffffu; memcpy((char *)d + 16, &big, 4); CHECK(pwc_parse(d, len, 77, &v), "an impossible count");
    ((char *)d)[0] ^= 1; CHECK(pwc_parse(d, len, 77, &v) && !v.n, "another format; nothing taken from any of them"); free(d);
    d = pwc_format(&t, 77, keep_even, &len); CHECK(d && len == sizeof(pwc_hdr) + 3994 * sizeof(pwc_ent), "records no longer in the list go"); free(d);
    for (uint64_t h = 1; h < 2 * PWC_MAX; h++) pwc_note(&v, h * 7919, 1000000, 0);
    CHECK(v.n == PWC_MAX, "capped");

    pwc_ent a = {1, 100, 0}, b = {1, 100, 1}, c = {1, 100, 4}, z = {1, 0, 1};
    CHECK(!pwc_score(NULL) && !pwc_score(&a) && pwc_score(&b) > pwc_score(&z) && pwc_score(&c) == 3 * pwc_score(&b), "scores");
    uint64_t s[10] = {0, 5, 0, 50, 0, 7, 0, 50, 0, 1}; uint32_t o[10];
    CHECK(pwc_order(s, 10, o) && o[0] == 3 && o[1] == 7 && o[2] == 5 && o[3] == 0 && o[4] == 1 && o[5] == 9, "the costliest first, ties and every fourth in the list's order");
    uint64_t zero[10] = {0}; pwc_order(zero, 10, o); ok = 1; for (uint32_t i = 0; i < 10; i++) ok &= o[i] == i;
    CHECK(ok, "nothing measured: the list's own order");
    enum { N = 5000 }; static uint64_t r[N]; static uint32_t q[N]; static uint8_t seen[N]; uint32_t x = 1;
    for (int i = 0; i < N; i++) { x = x * 1664525u + 1013904223u; r[i] = x >> 28; }
    CHECK(pwc_order(r, N, q), "a long list"); ok = 1; for (int i = 0; i < N; i++) { ok &= q[i] < N && !seen[q[i]]; if (q[i] < N) seen[q[i]] = 1; }
    CHECK(ok && pwc_order(r, 0, q), "each record once; an empty kind");
    free(t.s); free(u.s); free(v.s);
    printf("t_android_pwcost: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
