// The image nvnWindowAcquireTexture hands out (nvn_obj.h nvn_window_image): with a fixed number of active images they come round in order; when the game changes the number
// (SetNumActiveTextures: 2 of 3 and back, as a game going from 30 to 60 fps does), it is never the image just presented, and always the one acquired longest ago
#include <stdio.h>
#include "../../gfx/nvn/nvn_obj.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    for (int n = 1; n <= 4; n++) {
        uint8_t lru[4] = {0, 1, 2, 3};
        for (int i = 0; i < 12; i++) { int got = nvn_window_image(lru, n); CHECK(got == i % n, "%d images, acquire %d: image %d", n, i, got); }
    }
    uint8_t none[4] = {0, 1, 2, 3}; CHECK(nvn_window_image(none, 0) == 0 && none[3] == 3, "no image");
    for (int from = 2; from <= 4; from++) for (int to = 2; to <= 4; to++) for (int k = 0; k < 8; k++) {
        uint8_t lru[4] = {0, 1, 2, 3}; int at[4] = {-4, -3, -2, -1}, last = 0;
        for (int i = 0; i < k + from; i++) { last = nvn_window_image(lru, from); at[last] = i; }
        int got = nvn_window_image(lru, to), old = 0;
        for (int i = 1; i < to; i++) if (at[i] < at[old]) old = i;
        CHECK(got < to && got != last && got == old, "%d to %d images after %d: image %d, last %d, oldest %d", from, to, k, got, last, old);
    }
    printf("%s\n", fails ? "t_nvn_window: FAILED" : "t_nvn_window: ok");
    return fails != 0;
}
