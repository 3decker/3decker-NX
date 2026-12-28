// 3DECKER-NX: the picture touch-ups' numbers (vka_finish.h): what is off, what the limits are, where the picture lies in a turned swapchain image
#include <assert.h>
#include "../../gfx/vk_android/vka_finish.h"

int main(void) {
    vkfin f;
    const char *off[] = {NULL, "", "0,0,100,0,0,0", "0", "0,0", "nonsense", "-5,0,0,9,-1,0"};
    for (unsigned i = 0; i < sizeof off / sizeof *off; i++) { assert(!vkfin_parse(off[i], &f)); assert(f.gamma == 100 && !f.sharp && !f.vib && !f.cvd && !f.band && !f.edge); }
    const char *on[] = {"1", "0,-1", "0,0,99", "0,0,100,3", "0,0,100,0,1", "0,0,100,0,0,1"};
    for (unsigned i = 0; i < sizeof on / sizeof *on; i++) assert(vkfin_parse(on[i], &f));
    assert(vkfin_parse("900,-900,900,2,7,7", &f) && f.sharp == 100 && f.vib == -100 && f.gamma == 200 && f.cvd == 2 && f.band == 1 && f.edge == 1);
    assert(vkfin_parse("0,0,1", &f) && f.gamma == 50);

    // A 1920x1080 picture with bars left and right in a 2400x1080 window, held in all four ways: the same rectangle as the present's letterbox_turn
    int r[4];
    vkfin_rect(0, 2400, 1080, 240, 0, 1920, 1080, r); assert(r[0] == 240 && r[1] == 0 && r[2] == 2159 && r[3] == 1079);
    vkfin_rect(1, 1080, 2400, 240, 0, 1920, 1080, r); assert(r[0] == 0 && r[1] == 240 && r[2] == 1079 && r[3] == 2159);
    vkfin_rect(2, 2400, 1080, 200, 10, 1920, 1060, r); assert(r[0] == 280 && r[1] == 10 && r[2] == 2199 && r[3] == 1069);
    vkfin_rect(3, 1080, 2400, 200, 10, 1920, 1060, r); assert(r[0] == 10 && r[1] == 280 && r[2] == 1069 && r[3] == 2199);
    vkfin_rect(1, 1080, 2400, 200, 10, 1920, 1060, r); assert(r[0] == 10 && r[1] == 200 && r[2] == 1069 && r[3] == 2119);
    vkfin_rect(0, 1000, 1000, -100, -50, 1200, 1100, r); assert(r[0] == 0 && r[1] == 0 && r[2] == 999 && r[3] == 999);   // zoomed past the window

    vkfin_pc p; vkfin_parse("50,0,100,0,0,0", &f); vkfin_fill(&f, r, 1.5f, &p);
    assert(p.a[0] == 0.5f && p.a[2] == 1 && p.a[3] == 0 && !p.b[1] && !p.b[2]);   // sharpening alone: no dither, the edges left alone
    vkfin_parse("0,20,125,0,0,1", &f); vkfin_fill(&f, r, 9, &p); assert(p.a[3] == 3 && p.b[2] && p.a[2] == 0.8f);
    vkfin_fill(&f, r, 0.5f, &p); assert(p.a[3] == 1);
    assert(sizeof(vkfin_pc) == 48);
    puts("OK android_finish: off values, limits, turned rectangles, push constants");
}
