// 3DECKER-NX: which holders put off the remake of an image with storage use (dm/gfx/vk_android/vka_imgholds.h). A small model of the present's ring: three slots, each keeping the
// window texture it showed until the slot is used again, and a game that binds the next window texture as a shader image each frame.
#include <stdio.h>
#include "../../gfx/vk_android/vka_imgholds.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { int holds, rec, storage; } img;
// frames of nwin window textures from the first one, storage bindings from frame first on; how many bindings went nowhere
static int lost(int nwin, int first, int frames, int held_ok) {
    img w[4] = {{0}}; img *slot[3] = {0}; int n = 0;
    for (int f = 0; f < frames; f++) {
        img *im = &w[f % nwin];
        if (f >= first && !im->storage) { im->holds++; if (vkih_may_remake(im->holds, 0, im->rec, held_ok, 0)) im->storage = 1; else n++; im->holds--; }
        img **s = &slot[f % 3]; if (*s) { (*s)->holds--; (*s)->rec--; }
        im->holds++; im->rec++; *s = im;   // presented: its commands are recorded, the slot holds it
    }
    return n;
}

int main(void) {
    CHECK(vkih_may_remake(1, 0, 0, 0, 0), "the binding's own hold");
    CHECK(!vkih_may_remake(2, 0, 1, 0, 0), "a present's hold, switch off: as before");
    CHECK(vkih_may_remake(2, 0, 1, 0, 1), "the declared-format remake takes one more, as before");
    CHECK(vkih_may_remake(2, 1, 0, 0, 0), "a readback's hold does not count, as before");
    CHECK(vkih_may_remake(3, 0, 2, 1, 0), "two recorded presents, switch on");
    CHECK(!vkih_may_remake(3, 0, 1, 1, 0), "a present still to be recorded reads the VkImage unlocked: not now");
    CHECK(vkih_blocking(1, 0, 1, 1) == 0 && vkih_blocking(1, 0, 1, 0) == 1 && vkih_blocking(0, 0, 1, 1) == 0, "the pass is ended for a remake that will run");
    // Bound from the first frame on: every window texture is remade before a present holds it. Bound later (after a movie or a loading screen): never, without the switch
    CHECK(lost(3, 0, 60, 0) == 0, "bound from the first frame");
    CHECK(lost(3, 10, 60, 0) == 50, "three window textures, bound from frame 10: %d of 50 lost", lost(3, 10, 60, 0));
    CHECK(lost(2, 10, 60, 0) == 50, "two window textures: %d of 50 lost", lost(2, 10, 60, 0));
    CHECK(lost(3, 10, 60, 1) == 0 && lost(2, 10, 60, 1) == 0, "with the switch none is");
    printf("t_android_imgholds: %s\n", fails ? "FAILED" : "ok");
    return fails != 0;
}
