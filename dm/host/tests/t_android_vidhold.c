// 3DECKER-NX: a video the game decodes on its own threads (dm/gfx/vk_android/vka_vidhold.h): how long a submission's replay is held, and when a copy is made again
#include <stdio.h>
#ifdef VKVH_MALI
#include "../../gfx/vk_android_mali/vka_vidhold.h"
#else
#include "../../gfx/vk_android/vka_vidhold.h"
#endif

static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, what); } } while (0)
#define MS 1000000ull

int main(void) {
    const uint64_t T = 5000 * MS; int cut = 0;
    CHECK(vkvh_wait(T, T, T - MS, 0, 9, 0, 0, &cut) == 0, "off (every other game): never held");
    CHECK(vkvh_wait(T, 0, T - MS, 8, 9, 0, 0, &cut) == 0, "a submission without its time: not held");
    CHECK(vkvh_wait(T, T, 0, 8, 9, 0, 0, &cut) == 0, "no video plane copied yet: not held");
    CHECK(vkvh_wait(T, T, T - 250 * MS, 8, 9, 0, 0, &cut) == 0, "the last plane a quarter of a second ago: play, not held");
    CHECK(vkvh_wait(T, T, T - 249 * MS, 8, 9, 0, 0, &cut) == VKVH_STEP_NS, "a video plays: held a step at a time");
    CHECK(vkvh_wait(T + MS, T, T + MS / 2, 8, 9, 0, 0, &cut) == VKVH_STEP_NS, "a plane copied after the submission counts too");
    CHECK(vkvh_wait(T + 8 * MS - 1000, T, T, 8, 9, 0, 0, &cut) == 1000, "the last step ends at the due time");
    CHECK(vkvh_wait(T + 8 * MS, T, T, 8, 9, 0, 0, &cut) == 0 && !cut, "due: replayed, nothing cut");
    CHECK(vkvh_wait(T, T, T, 8, 9, 8, 0, &cut) != 0 && !cut, "a game thread waits for earlier work: still held");
    CHECK(vkvh_wait(T, T, T, 8, 9, 9, 0, &cut) == 0 && cut, "a game thread waits for this work: replayed now");
    cut = 0; CHECK(vkvh_wait(T, T, T, 8, 9, 12, 0, &cut) == 0 && cut, "or for later work");
    cut = 0; CHECK(vkvh_wait(T, T, T, 8, 9, 0, 1, &cut) == 0 && cut, "or for room in the queue");
    uint64_t now = T, w; int n = 0; cut = 0;
    while ((w = vkvh_wait(now, T, T, 8, 9, 0, 0, &cut)) && n < 1000) { now += w; n++; }
    CHECK(now == T + 8 * MS && n == 32, "the whole hold is the delay, no more");
    now = T; n = 0; while ((w = vkvh_wait(now, T, T, 1000000, 9, 0, 0, &cut)) && n < 1000) { now += w; n++; }
    CHECK(now == T + VKVH_MAX_MS * MS, "a mistyped delay is capped");
    CHECK(vkvh_plane(1, 1, 640) && vkvh_plane(1, 1, 1280), "a decoder's planes");
    CHECK(!vkvh_plane(1, 1, 320) && !vkvh_plane(4, 1, 1280) && !vkvh_plane(8, 4, 1280), "not a small one, a colour one or a block format");
    CHECK(!vkvh_again(0, 0, 1), "off: one copy, whatever the CPU does");
    CHECK(vkvh_again(0, 8, 1) && vkvh_again(7, 8, 1) && !vkvh_again(8, 8, 1), "written meanwhile: again, at most that many times");
    CHECK(!vkvh_again(0, 8, 0), "not written meanwhile: once");
    printf("t_android_vidhold: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
