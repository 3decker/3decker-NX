// The cores of the replay's threads (vka_cores.h)
#include <stdio.h>
#include "../../gfx/vk_android/vka_cores.h"
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAIL line %d: %s\n", __LINE__, #c); } } while (0)
int main(void) {
    unsigned g3[8] = {341, 341, 870, 870, 870, 821, 821, 1024}, same[8] = {5, 5, 5, 5, 5, 5, 5, 5}, two[8] = {760, 760, 760, 760, 760, 760, 1024, 1024}, hole[4] = {1, 0, 2, 3};
    CHECK(vkc_prime(g3, 8) == 0x80); CHECK(vkc_prime(same, 8) == 0); CHECK(vkc_prime(two, 8) == 0xc0); CHECK(vkc_prime(hole, 4) == 0); CHECK(vkc_prime(g3, 0) == 0);
    for (int r = VKC_OTHER; r <= VKC_ENC; r++) { CHECK(vkc_mask(r, 0, 0xff, 0x80) == 0xff); CHECK(vkc_mask(r, 3, 0xff, 0) == 0xff); }
    CHECK(vkc_mask(VKC_BG, 1, 0xff, 0x80) == 0x7f); CHECK(vkc_mask(VKC_REPLAY, 1, 0xff, 0x80) == 0xff); CHECK(vkc_mask(VKC_ENC, 1, 0xff, 0x80) == 0xff);
    CHECK(vkc_mask(VKC_BG, 2, 0xff, 0x80) == 0xff); CHECK(vkc_mask(VKC_REPLAY, 2, 0xff, 0x80) == 0x80); CHECK(vkc_mask(VKC_ENC, 3, 0xff, 0x80) == 0x7f); CHECK(vkc_mask(VKC_OTHER, 3, 0xff, 0x80) == 0xff);
    CHECK(vkc_mask(VKC_REPLAY, 2, 0x7f, 0x80) == 0x7f);   // the prime core is not the process's: as it was
    CHECK(vkc_role("vk-psoasync") == VKC_BG && vkc_role("vk-replay") == VKC_REPLAY && vkc_role("vk-enc") == VKC_ENC && vkc_role("vk-present") == VKC_OTHER);
    char c[16]; uint64_t t = 0; int cpu = -1;
    CHECK(vkc_stat("123 (0x100c Rend) er) S 1 2 3 0 -1 4194304 10 0 0 0 250 50 0 0 12 -8 90 0 555 1 2 3 4 5 6 7 8 9 10 11 12 13 14 0 17 7 0 0", c, &t, &cpu) && t == 300 && cpu == 7 && !strcmp(c, "0x100c Rend) er"));
    CHECK(!vkc_stat("123 (x) S 1 2 3", c, &t, &cpu)); CHECK(!vkc_stat("", c, &t, &cpu));
    printf("t_android_cores: %s\n", fails ? "FAIL" : "ok"); return fails != 0;
}
