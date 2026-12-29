// The dispatches recorded and not run (dm/gfx/vk_android/vka_dispmiss.h): every reason named, recorded less run is what is named, a line of bounded size, only what came since the last one
#include <stdlib.h>
#include "../../gfx/vk_android/vka_dispmiss.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int where(uint64_t a, const char **n, uint64_t *off) { *n = "main"; *off = a - 0x80000000ull; return 1; }
enum { MAIN = 0x80000000 };

int main(void) {
    static vkdm m; static vkdm_was was; char b[900];
    // Nothing recorded, or all of it run: no line
    CHECK(!vkdm_text(b, sizeof b, &m, &was, 1800, where) && !b[0], "%s", b);
    for (int i = 0; i < 21 * 1800; i++) vkdm_op(&m, VKDM_RAN, 0xc6beba24, MAIN + 0x100);
    CHECK(!vkdm_text(b, sizeof b, &m, &was, 3600, where) && !b[0], "%s", b);

    // World War Z's shape: 23 recorded, 21 run, two of one shader left out
    for (int f = 0; f < 1800; f++) { for (int i = 0; i < 21; i++) vkdm_op(&m, VKDM_RAN, 0xc6beba24, MAIN + 0x100); for (int i = 0; i < 2; i++) vkdm_op(&m, VKDM_MISSING, 0x04297aa0af6238f5ull, MAIN + 0x1d4ea48); }
    CHECK(vkdm_text(b, sizeof b, &m, &was, 5400, where), "no line");
    CHECK(!strcmp(b, "dispatches not run up to frame 5400: 2.0 a frame of 23.0 recorded; 04297aa0af6238f5 from main+0x1d4ea48 2.0 a frame: not in the shader library"), "%s", b);
    CHECK(!vkdm_text(b, sizeof b, &m, &was, 7200, where), "said twice: %s", b);

    // Each reason has a name of its own, the names hold nothing a report's other patterns or a line's cut would take, and the count is recorded less run
    for (int w = VKDM_OTHER; w < VKDM_N; w++) {
        for (int v = VKDM_OTHER; v < w; v++) CHECK(strcmp(vkdm_name[w], vkdm_name[v]), "two reasons read the same: %s", vkdm_name[w]);
        CHECK(!strstr(vkdm_name[w], "[RED]") && !strchr(vkdm_name[w], '\n'), "%s", vkdm_name[w]);
        for (int i = 0; i < 1800; i++) { vkdm_op(&m, VKDM_RAN, 1, 2); vkdm_op(&m, w, 0xabc, MAIN + 16); }
        char want[300]; uint64_t f = was.frame + 1800;
        snprintf(want, sizeof want, "dispatches not run up to frame %llu: 1.0 a frame of 2.0 recorded; 0000000000000abc from main+0x10 1.0 a frame: %s", (unsigned long long)f, vkdm_name[w]);
        CHECK(vkdm_text(b, sizeof b, &m, &was, f, where) && !strcmp(b, want), "%s", b);
    }
    vkdm_op(&m, 99, 5, MAIN); vkdm_op(&m, -1, 0, MAIN);   // a reason nobody named, and a shader with no key: still counted
    CHECK(vkdm_text(b, sizeof b, &m, &was, was.frame + 1800, where) && strstr(b, "0000000000000005 from main+0 1 in all: reason not noted") && strstr(b, "a shader with no key from main+0 1 in all: reason not noted"), "%s", b);

    // The render condition's draws, alone and with dispatches
    for (int i = 0; i < 900; i++) vkdm_inc(&m.cond_draws);
    CHECK(vkdm_text(b, sizeof b, &m, &was, was.frame + 1800, where) && strstr(b, ": 0.0 a frame of 0.0 recorded; draws left out by a render condition 0.5 a frame"), "%s", b);

    // More kinds than the line names: the worst first, the rest summed; more than the table holds: counted all the same. In every case recorded less run is the sum
    for (int k = 0; k < 400; k++) for (int i = 0; i <= (k < 10 ? 100 * (10 - k) : 0); i++) vkdm_op(&m, VKDM_COND, 0xf000 + (uint64_t)k, UINT64_MAX - (uint64_t)k);
    for (int i = 0; i < 77; i++) vkdm_op(&m, VKDM_RAN, 3, 4);
    vkdm_was p = was; CHECK(vkdm_text(b, sizeof b, &m, &was, was.frame + 1800, where), "no line");
    const char *at = strstr(b, "000000000000f000 from"), *next = strstr(b, "000000000000f001 from"); CHECK(at && next && at < next && !strstr(b, "000000000000f006 from") && strstr(b, "; others "), "%s", b);
    CHECK(was.rec - p.rec - 77 == was.miss - p.miss, "recorded less run");
    CHECK(m.rec == m.run + m.miss, "recorded %llu, run %llu, missed %llu", (unsigned long long)m.rec, (unsigned long long)m.run, (unsigned long long)m.miss);
    uint64_t s = m.full; for (int i = 0; i < VKDM_SLOTS; i++) s += m.s[i].n;
    CHECK(s == m.miss && m.full, "the table's sum %llu, missed %llu", (unsigned long long)s, (unsigned long long)m.miss);
    CHECK(strlen(b) < 900 - 60, "the longest line has %zu characters", strlen(b));

    // No room: always ended, never past the end
    for (size_t n = 0; n < 300; n++) {
        vkdm_was q = p; char *c = malloc(301); memset(c, 'x', 301); vkdm_text(c, n, &m, &q, p.frame + 1800, where);
        CHECK((!n || strnlen(c, n) < n) && c[n] == 'x', "size %zu", n); free(c);
    }
    if (!fails) printf("t_dispmiss: OK\n");
    return fails != 0;
}
