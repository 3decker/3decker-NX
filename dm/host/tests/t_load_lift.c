// Loading screens above the frame limit (hle_fpslock.c load_tick, DM_FAST_LOADS; peanuts-docs/reference/frame-rate.md): the limit goes only while a loading screen reads files.
// The draws a frame are Xenoblade Chronicles 3's, as the replay counted them on a phone.
#include "../load_lift.h"
#include <assert.h>
#include <stdio.h>

enum { LOADING = 27, NOTICE = 23, TITLE = 300, FIELD = 1300 };
static const uint64_t FRAME = 33333333ull;   // the 30 fps limit
static struct load_lift L;
static uint64_t now = 5000000000ull, draws, read_at;
static int frames(int n, int d, int reads) {   // n frames of d draws; the answer at the last
    int lift = 0;
    for (int i = 0; i < n; i++) { now += FRAME; draws += (uint64_t)d; if (reads) read_at = now - FRAME / 2; lift = load_lift_step(&L, draws, read_at, now); }
    return lift;
}

int main(void) {
    assert(!frames(60, NOTICE, 0));   // nothing read yet
    assert(!frames(60, FIELD, 1));    // the field reads files as it is played
    assert(!frames(60, TITLE, 1));    // so do the title and the menus
    assert(!frames(14, LOADING, 1) && !frames(1, FIELD, 1));   // under half a second of black between two shots of a cutscene
    assert(frames(15, LOADING, 1));
    assert(!frames(1, FIELD, 1));     // the first frame of the field is under the limit again
    assert(frames(30, LOADING, 1) && frames(29, LOADING, 0));   // a pause between two reads
    assert(!frames(2, LOADING, 0));   // over a second without one: a notice that waits for a button
    assert(!frames(300, NOTICE, 0));
    assert(frames(1, LOADING, 1));    // still light, reading again
    read_at = now + 1000; assert(load_lift_step(&L, draws, read_at, now));   // a read that ended on another thread after this present took the time
    puts("Loading screens: light frames with files read, cutscene holds, saving notices, title, menus and field passed");
}
