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
// The targets set again (SET_RT) while their pass was open, then a draw that samples its depth: that draw ended the pass, for the depth written before the SET_RT
// (DM_VK_RT_UNWRITTEN). why: what bar_hazard says of the draw. 4: it writes no memory, reads no texture pool, and every target it samples is one the pass has not written, so it reads
// what it would in the pass opened again. mem: a draw of the pass wrote memory; other: the pass has writes the attachment bits do not hold (block-texel aliases, shadows of
// compressed targets, a transform feedback draw). The pass's end made those visible too, with no barrier of the game's: it ends as before.
// The end left out is owed: the first draw after it that needs what it would have made visible (it writes memory, reads a texture pool, or samples a target written since the pass
// really began) ends the pass. It also kept later writes to a target away from the samples before it (on a tiler a tile's store comes before the next tile's samples), so a draw or
// clear that writes a target sampled before it (held) ends the pass too. The checks that end passes without the switch go on as if the end had taken place (vkpb_as), also in
// the pass opened after the owed one, so every end but those left out still comes. smp: the targets the pass's draws sampled before this one; writes: those this draw writes
static inline int vkpb_rt_keeps(int why, int mem, int other, unsigned smp, unsigned writes) { return why == 4 && !mem && !other && !(smp & writes); }
static inline int vkpb_owed(int why, unsigned held, unsigned writes) { return (why && why != 4) || (held & writes); }   // why: with the attachments written since the pass really began
enum { VKPB_ANY = 0x1ff };   // sampled at no known slot: any of them
typedef struct { int on, dread, cont, pend, met; unsigned wrote; } vkpb_as;   // what those checks know of the pass, kept over an owed end (met: a game barrier came with no pass open; its call to end the pass ends nothing)
// Why a pass ended (vka_rp_end_why), for the count of passes opened again over the same targets with nothing recorded between
enum { VKPB_E_OTHER, VKPB_E_MEM, VKPB_E_POOL, VKPB_E_WRITTEN, VKPB_E_UNWRITTEN, VKPB_E_GAMEBAR, VKPB_E_DSAMP, VKPB_E_DWRITE, VKPB_E_IMAGES, VKPB_E_UPDATE, VKPB_E_MESH, VKPB_E_AREA, VKPB_E_OWED, VKPB_E_N };   // 1-4: bar_hazard's causes
#endif
