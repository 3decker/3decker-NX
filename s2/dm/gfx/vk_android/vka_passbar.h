// A game barrier taken inside a draw pass (vka_draw.c vka_rp_game_barrier, DM_VK_BAR_KEEP) and the draws after it that sample the pass's own targets, as pure logic, free of
// Vulkan so the unit test (dm/host/tests/t_android_passbar.c) can check it.
// Such a draw ended the pass whenever it sampled an attachment. Ending it gives the draw the attachment as the pass's draws left it, so it is needed only when a draw or a
// clear of the pass wrote that attachment: one the pass has only tested against or left alone still holds what the barrier before the pass made visible, and the pass that
// would be opened again would load and sample the same texels.
// Every write since the pass began counts, not only those before the game barrier: a write after it, sampled with no barrier of its own between, was visible through the split
// alone. A split left out keeps the barrier pending, so the next draw that samples a written target still ends the pass.
#ifndef VKA_PASSBAR_H
#define VKA_PASSBAR_H
enum { VKPB_DEPTH = 1 << 8 };   // attachments as bits: colour slots 0-7, the depth / stencil attachment
// With a game barrier pending in the pass: a draw sampling these attachments (0: not known which) ends it. wrote: the attachments written since the pass began
static inline int vkpb_ends(unsigned wrote, unsigned sampled) { return !sampled || (wrote & sampled) != 0; }
#endif
