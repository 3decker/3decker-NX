// 3DECKER-NX: vka_poolread.h (after peanuts-native #3845 by ayahak2, GPL-3.0-or-later): the texture IDs read through the pool, by serial
#include <stdio.h>
#include "../../gfx/vk_android/vka_poolread.h"
static vkpr T, G;
static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)
int main(void) {
    int o[VKPR_WAYS];
    CHECK(vkpr_ids(&T, 5, o) == 0);
    vkpr_add(&T, 0, 7); vkpr_add(&T, 5, 0); CHECK(vkpr_ids(&T, 0, o) == 0 && vkpr_ids(&T, 5, o) == 0);
    vkpr_add(&T, 5, 100); vkpr_add(&T, 5, 100); CHECK(vkpr_ids(&T, 5, o) == 1 && o[0] == 100);
    vkpr_add(&T, 5, 101); CHECK(vkpr_ids(&T, 5, o) == 2 && o[0] == 100 && o[1] == 101);
    for (int i = 0; i < 20; i++) vkpr_add(&T, 5, 200 + i);          // a full set: the oldest go, never more than the ways
    CHECK(vkpr_ids(&T, 5, o) == VKPR_WAYS);
    int newest = 0; for (int i = 0; i < VKPR_WAYS; i++) { CHECK(o[i] >= 212 && o[i] < 220); newest |= o[i] == 219; } CHECK(newest);
    for (uint64_t s = 1000; s < 14000; s++) { CHECK(vkpr_set(s) < VKPR_SETS); vkpr_add(&T, s, (int)s + 1); }   // DOOM Eternal's 13,000 serials
    int kept = 0; for (uint64_t s = 1000; s < 14000; s++) { int n = vkpr_ids(&T, s, o); CHECK(n <= 1); if (n) { CHECK(o[0] == (int)s + 1); kept++; } }
    CHECK(kept > 12900);
    int o2[2 * VKPR_WAYS]; vkpr_add(&T, 90001, 300); vkpr_add(&G, 90001, 300); vkpr_add(&G, 90001, 301); vkpr_add(&G, 90002, 302);   // read before, and the target table
    CHECK(vkpr_ids_more(&G, 90001, o2, vkpr_ids(&T, 90001, o2)) == 2 && o2[0] == 300 && o2[1] == 301);
    CHECK(vkpr_ids_more(&G, 90002, o2, vkpr_ids(&T, 90002, o2)) == 1 && o2[0] == 302 && vkpr_ids_more(&G, 90003, o2, 0) == 0);
    for (int i = 0; i < VKPR_WAYS; i++) { vkpr_add(&T, 90004, 400 + i); vkpr_add(&G, 90004, 500 + i); }
    CHECK(vkpr_ids_more(&G, 90004, o2, vkpr_ids(&T, 90004, o2)) == 2 * VKPR_WAYS);
    printf("%s: kept %d of 13000\n", fails ? "FAIL" : "ok", kept);
    return fails != 0;
}
