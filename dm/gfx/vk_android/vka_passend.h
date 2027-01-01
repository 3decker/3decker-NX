// 3DECKER-NX: why a render pass ended (vka_draw.c vka_rp_end_why), for the replay statistics: the passes opened again over the same targets with nothing recorded between are work a tile
// renderer does twice, and the cause says where to look. 1-4: a draw after a game barrier taken inside the pass (bar_why): it writes memory, reads the texture pool, samples a target the
// pass has written, or only targets it has not
#ifndef VKA_PASSEND_H
#define VKA_PASSEND_H
enum { VKPE_OTHER, VKPE_MEM, VKPE_POOL, VKPE_WRITTEN, VKPE_UNWRITTEN, VKPE_GAMEBAR, VKPE_DSAMP, VKPE_DWRITE, VKPE_IMAGES, VKPE_UPDATE, VKPE_MESH, VKPE_AREA, VKPE_N };
enum { VKPE_DEPTH = 1 << 8 };   // attachments as bits: colour slots 0-7, the depth / stencil attachment
void vka_rp_end_why(int why);
#endif
