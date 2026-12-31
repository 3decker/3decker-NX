// When a loading screen is on, for the frame limit it runs under (hle_fpslock.c load_tick), kept apart so a test can drive it with its own clock.
// Loading is both: the last LOAD_RUN presents drew at most LOAD_DRAWS draws each, and the game read LOAD_BYTES from its files in about the last second. LOAD_RUN keeps a short
// black hold in a cutscene out; the bytes keep out a light screen that waits for the player (a saving notice) and a 2D game or a menu whose music is streamed from a file: 48 kHz
// stereo without compression is 0.19 MB a second. Xenoblade Chronicles 3 draws 22 to 27 a frame on its loading screen, 300 and more on its title and menus, 1,300 and more in the
// field; its music reads 0.03 MB a second, its loads 9 MB and more (its start 2).
#ifndef DM_LOAD_LIFT_H
#define DM_LOAD_LIFT_H
#include <stdint.h>
enum { LOAD_DRAWS = 100, LOAD_RUN = 15, LOAD_BYTES = 1 << 20, LOAD_MARKS = 9 };
#define LOAD_MARK_NS 125000000ull
struct load_lift { uint64_t draws, marked, read[LOAD_MARKS]; uint32_t light, mark; };   // read: the bytes read so far at each mark; the oldest of them is a second old
// At each present: draws, the replay's total so far; read, the bytes read from files so far
static inline int load_lift_step(struct load_lift *s, uint64_t draws, uint64_t read, uint64_t now) {
    s->light = draws - s->draws <= LOAD_DRAWS ? s->light + 1 : 0;
    s->draws = draws;
    if (now - s->marked >= LOAD_MARK_NS) { s->marked = now; s->mark = (s->mark + 1) % LOAD_MARKS; s->read[s->mark] = read; }
    return s->light >= LOAD_RUN && read - s->read[(s->mark + 1) % LOAD_MARKS] >= LOAD_BYTES;
}
#endif
