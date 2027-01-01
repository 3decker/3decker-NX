// 3DECKER-NX: what a game's render conditions (SetRenderEnableConditional) left out of the picture, for one line of the log. A condition compares two counters in memory. When a report this host
// wrote is behind one of them, the answer is known; when none is, the replay reads what memory holds as it records, maybe before the game's own GPU work has written it, and a mesh in view goes
// (Portal 2's cubes, Marvel Ultimate Alliance 3's black characters: peanuts-docs/reference/rendering.md). Until now no log said how many draws were left out on which of the two grounds. Reports do not carry the line (Feedback.java, kind parts).
// The same file for both Switch 1 engines. Free of Vulkan and of the game (dm/tools/tests/test_render_cond_line.py)
#ifndef NVN_RCSTAT_H
#define NVN_RCSTAT_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
typedef struct { uint64_t asked, skipped, draws, unwritten, kept; } nvn_rcs;   // draws: those a condition said no to; unwritten: of them, those whose two counters no report of this run wrote; kept: drawn all the same (DM_VK_RC_UNWRITTEN)
static inline void nvn_rcs_cond(nvn_rcs *s, int skip) { s->asked++; s->skipped += skip != 0; }
static inline void nvn_rcs_draw(nvn_rcs *s, int unwritten, int kept) { s->draws++; s->unwritten += unwritten != 0; s->kept += kept != 0; }
// The line of what came since *was; 0 and an empty b when no condition said no to a draw. Off, the unwritten ones are what DM_VK_RC_UNWRITTEN=1 would change; on, what it did
static inline int nvn_rcs_text(char *b, size_t n, const nvn_rcs *s, nvn_rcs *was, double frames) {
    nvn_rcs d = {s->asked - was->asked, s->skipped - was->skipped, s->draws - was->draws, s->unwritten - was->unwritten, s->kept - was->kept};
    *was = *s; if (n) b[0] = 0;
    if (!n || frames <= 0 || !d.draws) return 0;
    if (d.kept) snprintf(b, n, "render conditions per frame: %.2f asked, %.2f said no: %.2f draws left out; %.2f more drawn all the same, on counters no report wrote (DM_VK_RC_UNWRITTEN=1; %llu in this run)",
                         d.asked / frames, d.skipped / frames, (d.draws - d.kept) / frames, d.kept / frames, (unsigned long long)s->kept);
    else snprintf(b, n, "render conditions per frame: %.2f asked, %.2f said no: %.2f draws left out, %.2f of them on counters no report wrote, read from memory (%llu in this run; DM_VK_RC_UNWRITTEN=1 draws those, DM_RENDER_COND=0 everything)",
                  d.asked / frames, d.skipped / frames, d.draws / frames, d.unwritten / frames, (unsigned long long)s->unwritten);
    return 1;
}
#endif
