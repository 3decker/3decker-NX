// When a loading screen is on, for the frame limit it runs under (hle_fpslock.c load_tick), kept apart so a test can drive it with its own clock.
// Loading is both: the last LOAD_RUN presents drew at most LOAD_DRAWS draws each, and the game read a file within LOAD_READ_NS. LOAD_RUN keeps a short black hold in a cutscene
// out; the reads keep out a light screen that waits for the player (a saving notice). Xenoblade Chronicles 3 draws 22 to 27 a frame on its loading screen, 300 and more on its
// title and menus, 1,300 and more in the field.
#ifndef DM_LOAD_LIFT_H
#define DM_LOAD_LIFT_H
#include <stdint.h>
enum { LOAD_DRAWS = 100, LOAD_RUN = 15 };
#define LOAD_READ_NS 1000000000ull
struct load_lift { uint64_t draws; uint32_t light; };
// At each present: draws, the replay's total so far; read_at, the end of the last file read (0: none yet)
static inline int load_lift_step(struct load_lift *s, uint64_t draws, uint64_t read_at, uint64_t now) {
    s->light = draws - s->draws <= LOAD_DRAWS ? s->light + 1 : 0;
    s->draws = draws;
    return s->light >= LOAD_RUN && read_at && (now < read_at || now - read_at < LOAD_READ_NS);   // now < read_at: another thread's read ended after now was taken
}
#endif
