// A swapchain the driver refuses (reports #692, #551): the tries with another usage or format, and the wait between rounds (dm/gfx/vk_android/vka_swapalt.h; vka_present.c swap_create)
#include <stdio.h>
#include "../../gfx/vk_android/vka_swapalt.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    vksa_try t[VKSA_MAX];
    uint32_t phone[] = {37, 43, 4, 97, 64};   // RGBA8, its sRGB twin, RGB565, RGBA16F, A2B10G10R10
    int n = vksa_tries(37, phone, 5, t);
    CHECK(n == 4, "%d tries", n);
    CHECK(t[0].format == 37 && t[0].usage == 0x12, "the first try is not the usual one");
    CHECK(t[1].format == 37 && t[1].usage == 0x10, "the second try is not the same format without transfers");
    CHECK(t[2].format == 64 && t[3].format == 4, "the other formats: %u, %u", t[2].format, t[3].format);
    for (int i = 0; i < n; i++) CHECK(t[i].format != 43 && (t[i].usage & 0x10), "try %d: sRGB, or not an attachment", i);
    n = vksa_tries(37, phone, 0, t); CHECK(n == 2, "no format listed: %d tries", n);
    uint32_t twice[] = {44, 44, 37, 64, 4, 37}; n = vksa_tries(43, twice, 6, t); CHECK(n == VKSA_MAX, "a format listed twice: %d tries", n);

    CHECK(vksa_retryable(-1000072003) && vksa_refusal(-1000072003), "the reports' error");
    CHECK(!vksa_retryable(-1000000000) && !vksa_retryable(-4) && !vksa_retryable(-1000000001) && !vksa_retryable(0), "surface lost, device lost, window in use, success");
    CHECK(!vksa_refusal(-3), "an init failure is not said to be the driver's refusal");

    // An hour of presents at 60 fps on a driver that always refuses: few rounds, never none for more than the longest wait
    vksa_wait w = {0}; int rounds = 0; uint64_t last = 0, gap = 0, s = 1000000000ull;
    for (uint64_t now = s; now < 3600 * s; now += s / 60) if (vksa_may(&w, now)) { if (last && now - last > gap) gap = now - last; last = now; vksa_failed(&w, now); rounds++; }
    CHECK(rounds > 100 && rounds < 140, "%d rounds in an hour", rounds);
    CHECK(gap <= 31 * s, "a wait of %llu ns", (unsigned long long)gap);
    w = (vksa_wait){0}; vksa_failed(&w, 5 * s); CHECK(vksa_may(&w, 5 * s), "the second round waits");
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
