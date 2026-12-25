// 3DECKER-NX: a video the game decodes on threads of its own, shown whole (DM_VK_VIDEO_SETTLE=1, a game option, off by default). From Peanuts Native's open pull request
// #2797, 6880b478d by aaron4567891-prog, GPL-3.0 (two profile keys there). Free of Vulkan, so dm/host/tests/t_android_vidhold.c can check it.
// Mortal Kombat 1's render thread wakes its Bink decoder threads to finish a frame's planes (linear, one byte a texel) and submits the draw that shows them about 0.1 ms
// later without waiting; the decoders finish 2-5 ms after. The Switch's GPU reaches that draw later. Replayed at once, about one frame in ten took the planes half decoded:
// the picture before again, or a tear. Two parts:
//  - the hold (vka_worker.c replay_hold): a submission is replayed no sooner than DM_VK_REPLAY_DELAY_MS after the game submitted it. Only within VKVH_NEAR_NS of a copied
//    video plane, so play and menus get no delay. It ends early once a game thread waits for that submission's work or a later one, or for room in the queue;
//  - the settle (vka_tex.c upload_rows_tracked): a linear texture the CPU wrote into while it was copied is copied again, up to DM_VK_TEX_SETTLE times.
#ifndef VKA_VIDHOLD_H
#define VKA_VIDHOLD_H
#include <stdint.h>

#define VKVH_NEAR_NS 250000000ull   // a video plane copied this long before the submission: a video plays
#define VKVH_STEP_NS 250000ull      // the hold looks again this often
enum { VKVH_PLANE_W = 640, VKVH_DELAY_MS = 8, VKVH_TRIES = 8, VKVH_SETTLE_US = 300, VKVH_MAX_MS = 50 };
// A video's plane: one byte a texel, at least 640 wide (a glyph cache of that shape counts too, which costs only the hold)
static inline int vkvh_plane(unsigned bytes, unsigned block_w, unsigned w) { return bytes == 1 && block_w == 1 && w >= VKVH_PLANE_W; }
// How long the replay sleeps before it looks again, 0 = replay now. t_sub: when the game submitted it; plane: when a plane was last copied (0 never); fence: the
// submission's; blocked: the fence game threads wait for (0 none); room: game threads waiting for room in the queue. *cut = 1 when a waiting game thread ended the hold
static inline uint64_t vkvh_wait(uint64_t now, uint64_t t_sub, uint64_t plane, int ms, uint64_t fence, uint64_t blocked, int room, int *cut) {
    if (ms <= 0 || !plane || !t_sub) return 0;
    if (t_sub > plane && t_sub - plane >= VKVH_NEAR_NS) return 0;
    uint64_t due = t_sub + (uint64_t)(ms > VKVH_MAX_MS ? VKVH_MAX_MS : ms) * 1000000ull;
    if (now >= due) return 0;
    if ((blocked && blocked >= fence) || room > 0) { *cut = 1; return 0; }
    return due - now < VKVH_STEP_NS ? due - now : VKVH_STEP_NS;
}
// Whether a copy is made again: tries already made again, the most allowed, whether the CPU wrote the storage since the copy's stamp
static inline int vkvh_again(int tries, int most, int written) { return tries < most && written; }
#endif
