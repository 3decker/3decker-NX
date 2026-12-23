// The buffer object registry (nvn_bufreg.h): random put / change / remove against a plain array, and that it never touches the guest's objects. The second part is Breath of the
// Wild's crash at the end of a shrine: a buffer object's memory freed without nvnBufferFinalize and used again, then another buffer finalized.
#include "../nvn/nvn_bufreg.h"
#include <stdio.h>

static int g_fail, g_n;
#define CHECK(name, c) do { int ok_ = !!(c); g_n++; if (!ok_) g_fail++; printf("%-72s %s\n", name, ok_ ? "ok" : "FAILED"); } while (0)
static uint64_t rng = 88172645463325252ull;
static uint64_t rnd(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }

int main(void) {
    enum { N = 2000 };
    static struct { uint64_t w[6]; } obj[N]; static uint64_t addr[N], size[N];   // size 0: not in the registry
    nvn_bufreg r = {0}; int bad = 0, live = 0;
    memset(obj, 0xA5, sizeof obj);
    CHECK("an empty registry finds nothing and removes nothing", nvn_bufreg_find(&r, &obj[0]) < 0 && !nvn_bufreg_del(&r, &obj[0]));
    for (int t = 0; t < 400000 && !bad; t++) {
        int i = (int)(rnd() % N);
        if (rnd() % 5 < 3) {
            uint64_t a = 0x1000 * (1 + rnd() % 4), s = 0x100 * (1 + rnd() % 2); int same = size[i] == s && addr[i] == a;
            bad |= nvn_bufreg_put(&r, &obj[i], a, s) != !same; live += !size[i]; addr[i] = a; size[i] = s;
        } else { bad |= nvn_bufreg_del(&r, &obj[i]) != (size[i] != 0); live -= size[i] != 0; size[i] = 0; }
        bad |= r.n != live;
        int j = (int)(rnd() % N), k = nvn_bufreg_find(&r, &obj[j]);
        bad |= size[j] ? k < 0 || r.e[k].obj != (uint64_t)(uintptr_t)&obj[j] || r.e[k].addr != addr[j] || r.e[k].size != size[j] : k >= 0;
    }
    for (int i = 0; i < N; i++) bad |= (nvn_bufreg_find(&r, &obj[i]) >= 0) != (size[i] != 0);
    CHECK("400000 random operations agree with a plain array", !bad);
    int touched = 0; for (int i = 0; i < N; i++) for (int k = 0; k < 6; k++) touched |= obj[i].w[k] != 0xA5A5A5A5A5A5A5A5ull;
    CHECK("no object was written", !touched);

    nvn_bufreg b = {0}; static uint64_t A[6], B[6];
    nvn_bufreg_put(&b, A, 0x1000, 0x100); nvn_bufreg_put(&b, B, 0x2000, 0x100);
    B[2] = 0x405cb9569aull;                     // the game frees B's memory with no nvnBufferFinalize and keeps a pointer there (+0x10)
    nvn_bufreg_del(&b, A);                      // B's entry moves into A's slot
    CHECK("a pointer kept in a freed object's memory stays whole", B[2] == 0x405cb9569aull);
    CHECK("the moved entry is still found", nvn_bufreg_find(&b, B) == 0 && b.e[0].addr == 0x2000);
    printf("== %d checks, %d failed ==\n", g_n, g_fail);
    return g_fail != 0;
}
