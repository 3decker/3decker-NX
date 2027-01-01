// 3DECKER-NX: what a game's render conditions (SetRenderEnableConditional) left out of the picture, for one line of the log. A condition compares two counters in memory. When a report this host
// wrote is behind one of them, the answer is known; when none is, the replay reads what memory holds as it records, maybe before the game's own GPU work has written it, and a mesh in view goes
// (Portal 2's cubes, Marvel Ultimate Alliance 3's black characters: peanuts-docs/reference/rendering.md). Until now no log said how many draws were left out on which of the two grounds. Reports do not carry the line (Feedback.java, kind parts).
// The same file for both Switch 1 engines. Free of Vulkan and of the game (dm/tools/tests/test_render_cond_line.py)
#ifndef NVN_RCSTAT_H
#define NVN_RCSTAT_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
typedef struct { uint64_t asked, skipped, draws, unwritten; } nvn_rcs;   // unwritten: of the draws, those whose two counters no report of this run wrote
static inline void nvn_rcs_cond(nvn_rcs *s, int skip) { s->asked++; s->skipped += skip != 0; }
static inline void nvn_rcs_draw(nvn_rcs *s, int unwritten) { s->draws++; s->unwritten += unwritten != 0; }
// The line of what came since *was; 0 and an empty b when no draw was left out
static inline int nvn_rcs_text(char *b, size_t n, const nvn_rcs *s, nvn_rcs *was, double frames) {
    nvn_rcs d = {s->asked - was->asked, s->skipped - was->skipped, s->draws - was->draws, s->unwritten - was->unwritten};
    *was = *s; if (n) b[0] = 0;
    if (!n || frames <= 0 || !d.draws) return 0;
    snprintf(b, n, "render conditions per frame: %.1f asked, %.1f said no: %.1f draws left out, %.1f of them on counters no report wrote, read from memory (DM_RENDER_COND=0 draws everything)",
             d.asked / frames, d.skipped / frames, d.draws / frames, d.unwritten / frames);
    return 1;
}
#endif
