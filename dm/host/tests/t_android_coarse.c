// DM_VK_COARSE_PS (dm/gfx/vk_android/vka_coarse.h): a rate for each chosen pixel shader. The keys are full-screen light passes of 0100606026F12000, whose light mask is
// blurred afterwards and takes 2x2, where the light itself shows blocks at more than 2x1
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_coarse.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MASK 0x174f495733e0595eull
#define LIGHT 0xf754d7aa4af2fa44ull
#define OTHER 0xf8ebaca1487ecc89ull

int main(void) {
    vka_coarse_list l;
    // the mask's own rate, the light at the switch's, any other shader untouched
    CHECK(!vka_coarse_parse(&l, "174f495733e0595e:2,f754d7aa4af2fa44", 1), "a list with and without a rate is read whole");
    CHECK(vka_coarse_rate(&l, MASK) == 2, "the mask's own rate: %u", vka_coarse_rate(&l, MASK));
    CHECK(vka_coarse_rate(&l, LIGHT) == 1, "the light takes the switch's rate: %u", vka_coarse_rate(&l, LIGHT));
    CHECK(vka_coarse_rate(&l, OTHER) == 0, "a shader not listed runs once a pixel");
    // off by default: no list, no coarse shader
    CHECK(!vka_coarse_parse(&l, NULL, 1) && l.n == 0 && vka_coarse_rate(&l, MASK) == 0, "no list: nothing coarse");
    // a mistyped entry is told and never acts at a rate nobody asked for
    static const char *const bad[] = {"174f495733e0595e:4", "174f495733e0595e:22", "174f495733e0595e;2", ":2"};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++)
        CHECK(vka_coarse_parse(&l, bad[i], 1) == bad[i] && l.n == 0, "\"%s\" is refused", bad[i]);
    const char *s = "f754d7aa4af2fa44:1,mask:2";
    CHECK(vka_coarse_parse(&l, s, 2) == s + 19 && l.n == 1 && vka_coarse_rate(&l, LIGHT) == 1, "the entries before a mistyped one stay");
    // one shader more than the list holds: told, the list intact
    char many[33 * 8 + 1] = ""; for (int i = 1; i <= 33; i++) { char k[9]; snprintf(k, sizeof k, "%x,", 0x1000 + i); strcat(many, k); }
    const char *stop = vka_coarse_parse(&l, many, 1);
    CHECK(stop && !strcmp(stop, "1021,") && l.n == 32 && vka_coarse_rate(&l, 0x1020) == 1 && vka_coarse_rate(&l, 0x1021) == 0, "the 33rd shader is left out and told");
    if (!fails) printf("t_android_coarse: PASS\n");
    return fails != 0;
}
