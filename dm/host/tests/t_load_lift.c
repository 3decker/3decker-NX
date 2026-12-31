// Loading screens above the frame limit (hle_fpslock.c load_tick, DM_FAST_LOADS; peanuts-docs/reference/frame-rate.md): the limit goes only while a loading screen reads files.
// The draws a frame and the bytes a second are Xenoblade Chronicles 3's, as counted on a phone. Streamed music must not pass for a load (review of pull request 158).
#include "../load_lift.h"
#include <assert.h>
#include <stdio.h>

enum { LOADING = 27, NOTICE = 23, TITLE = 300, FIELD = 1300 };
enum { NONE = 0, MUSIC = 32768, PCM = 192000, LOAD = 9700000 };   // bytes a second: its field's music, 48 kHz stereo without compression, the least a fast travel read
static const uint64_t FRAME = 33333333ull;   // the 30 fps limit
static struct load_lift L;
static uint64_t now = 5000000000ull, draws, bytes;
static int frames(int n, int d, int rate) {   // n frames of d draws, rate bytes read a second; how many of them were a loading screen's
    int lifted = 0;
    for (int i = 0; i < n; i++) { now += FRAME; draws += (uint64_t)d; bytes += (uint64_t)rate / 30; lifted += load_lift_step(&L, draws, bytes, now); }
    return lifted;
}

int main(void) {
    assert(!frames(60, NOTICE, NONE));      // nothing read yet
    assert(!frames(60, FIELD, LOAD));       // the field reads files as it is played
    assert(!frames(60, TITLE, LOAD));       // so do the title and the menus
    assert(!frames(14, LOADING, LOAD) && !frames(1, FIELD, LOAD));   // under half a second of black between two shots of a cutscene
    assert(!frames(60, FIELD, MUSIC));
    assert(!frames(1800, NOTICE, MUSIC));   // a minute of a plain menu with its music
    assert(!frames(1800, NOTICE, PCM));
    assert(frames(30, LOADING, LOAD) >= 15 && frames(30, LOADING, LOAD) == 30);
    assert(!frames(1, FIELD, LOAD));        // the first frame of the field is under the limit again
    assert(frames(30, LOADING, LOAD) == 16 && frames(20, LOADING, NONE) == 20);   // a pause between two reads
    frames(20, LOADING, NONE);
    assert(!frames(300, NOTICE, MUSIC));    // over a second without a load's reads: a notice that waits for a button
    puts("Loading screens: light frames with a load's reads, streamed music, cutscene holds, saving notices, title, menus and field passed");
}
