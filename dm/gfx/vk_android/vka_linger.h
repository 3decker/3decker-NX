// PEANUTS: whether a texture object's image outlives the object (vka_tex.c linger_keep, "a GPU-drawn image outlives its texture object for two frames")
// A finalized texture object's image lingers for two frames so a texture of the same storage and shape initialized again takes it over: on the Switch the storage keeps
// its bytes. Before, only an image the GPU had already drawn (gpu_owned) lingered. The game thread runs ahead of the replay: Cult of the Lamb (issue #1499) finalizes and
// initializes again its dynamic-resolution scene targets in the frame that draws them, before the replay has recorded those draws, so the image was not GPU-drawn yet, went
// with its object, and the texture made again got a new, empty image: the scene read black for that frame (a one-frame black flash, the HUD still there).
// fresh: an image whose content is the GPU's (made ST_ZERO: a render target or copy destination) that was used this frame or the last lingers too
#pragma once
#include <stdint.h>
static inline int vkln_keep(int on, int has_mem, int gpu_owned, int refs, int lingering, int fresh, int gpu_content, uint64_t cur_frame, uint64_t last_frame) {
    if (!on || !has_mem || refs != 1 || lingering) return 0;
    if (gpu_owned) return 1;
    return fresh && gpu_content && last_frame && cur_frame <= last_frame + 1;
}
// 3DECKER-NX, from peanuts-native #3755 (TheRealGD2X): how many images may linger at once: 32, or VKLN_TOP with DM_VK_DEPTH_FOLLOW (a profile option can only pass 1);
// DM_VK_TEX_LINGER_MAX sets another number, 1 to VKLN_TOP. Past it the one lingering longest goes, even while the replay still needs it
enum { VKLN_DEFAULT = 32, VKLN_TOP = 512 };
static inline int vkln_max(int want, int follow) { return want < 0 ? (follow ? VKLN_TOP : VKLN_DEFAULT) : want < 1 ? 1 : want > VKLN_TOP ? VKLN_TOP : want; }
