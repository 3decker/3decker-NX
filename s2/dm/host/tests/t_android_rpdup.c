// 3DECKER-NX: a colour view bound at two slots of a pass (dm/gfx/vk_android/vka_rpdup.h): which slot keeps it, for the slots a draw writes
#include <stdio.h>
#include "../../gfx/vk_android/vka_rpdup.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    const uint8_t all[8] = {15, 15, 15, 15, 15, 15, 15, 15}, red1[8] = {15, 1, 0, 15, 15, 15, 15, 15};
    int8_t own[8];
    // the slots a draw writes: an output of the shader, a channel the game's mask lets through, a component the module writes
    CHECK(vkrd_writes(0x0b, 0xffffffff, all) == 0x0b, "every output");
    CHECK(vkrd_writes(0x0f, 0x0000f0ff, all) == 0x0b, "slot 2 masked off");
    CHECK(vkrd_writes(0x07, 0xffffffff, red1) == 0x03, "an output with no component");
    CHECK(vkrd_writes(0x02, 0x000000e0, red1) == 0, "the one component masked off");
    CHECK(vkrd_writes(0x80, 0xf0000000, all) == 0x80, "the last slot");
    // the owner
    CHECK(vkrd_owner(0x06, 0x0b) == 1 && vkrd_owner(0x18, 0x0b) == 3 && vkrd_owner(0x06, 0x04) == 2, "the written slot");
    CHECK(vkrd_owner(0x06, 0) == 1, "none written: the first");
    CHECK(vkrd_owner(0x06, 0x06) == -1 && vkrd_owner(0, 1) == -1, "both written, or no slot");
    // Breath of the Wild's pass: slots 1 and 2 the same view
    const uint64_t v[4] = {10, 20, 20, 30};
    CHECK(vkrd_plan(v, 4, 0x0b, own) == 0x04 && own[0] == 0 && own[1] == 1 && own[2] == 1 && own[3] == 3, "slot 2 empty, its clears to 1");
    CHECK(vkrd_plan(v, 4, 0x04, own) == 0x02 && own[1] == 2 && own[2] == 2, "slot 1 empty, its clears to 2");
    CHECK(vkrd_plan(v, 4, 0x06, own) == 0 && own[1] == 1 && own[2] == 2, "both written: as it was");
    // slots without an attachment are not one view; two pairs at once; three of the same; eight slots
    const uint64_t none[3] = {0, 0, 5}, two[4] = {1, 2, 1, 2}, three[3] = {7, 7, 7}, eight[8] = {1, 2, 3, 4, 5, 6, 7, 1};
    CHECK(vkrd_plan(none, 3, 7, own) == 0, "empty slots");
    CHECK(vkrd_plan(two, 4, 0x09, own) == 0x06 && own[2] == 0 && own[1] == 3, "two pairs");
    CHECK(vkrd_plan(three, 3, 0x02, own) == 0x05 && own[0] == 1 && own[2] == 1, "three slots");
    CHECK(vkrd_plan(eight, 8, 0x80, own) == 0x01 && own[0] == 7, "eight slots");
    printf("t_android_rpdup: %s\n", fails ? "FAILED" : "ok");
    return fails != 0;
}
