// 3DECKER-NX: which buffer textures start from zeros before their first write, and that each does so once (vka_fbzero.h, DM_VK_FRESH_BUF_ZERO)
#include <stdio.h>
#include "../../gfx/vk_android/vka_fbzero.h"
static int bad, n;
#define CHECK(c) do { n++; if (!(c)) { bad++; printf("FAIL line %d: %s\n", __LINE__, #c); } } while (0)
int main(void) {
    CHECK(vkfz_kind(1, 0, 1, 11264));    // Hogwarts Legacy's: 176 attributes of 64 particles
    CHECK(vkfz_kind(1, 0, 1, 64));
    CHECK(!vkfz_kind(1, 0, 1, 11258));   // not whole groups of 64
    CHECK(!vkfz_kind(1, 0, 1, 0));
    CHECK(!vkfz_kind(0, 0, 1, 11264));   // only read: its content is the game's
    CHECK(!vkfz_kind(1, 1, 1, 11264));   // an atomic
    CHECK(!vkfz_kind(1, 0, 0, 11264));   // another format
    vkfz_set s = {0};
    CHECK(!vkfz_first(&s, 0));
    CHECK(vkfz_first(&s, 7)); CHECK(!vkfz_first(&s, 7));   // the second write keeps the particles
    CHECK(vkfz_first(&s, 8)); CHECK(!vkfz_first(&s, 7)); CHECK(!vkfz_first(&s, 8));
    for (uint64_t v = 100; v < 5100; v++) if (!vkfz_first(&s, v)) { CHECK(!"new"); break; }   // through every growth
    for (uint64_t v = 100; v < 5100; v++) if (vkfz_first(&s, v)) { CHECK(!"kept"); break; }
    CHECK(!vkfz_first(&s, 7)); CHECK(s.n == 5002); CHECK(s.cap >= 2 * 5001);
    free(s.e);
    printf("t_android_fbzero: %d checks, %d failed\n", n, bad);
    return bad != 0;
}
