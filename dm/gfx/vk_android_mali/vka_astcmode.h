// 3DECKER-NX: which image views ask for ASTC decoded to 8 bits a channel (VK_EXT_astc_decode_mode; DM_VK_ASTC_UNORM8, idea from Valhall Native v2.0.0, GPL-3.0, written anew).
// A linear ASTC view decodes to 16-bit floats unless the view says otherwise, twice the room in the GPU's texture cache; an sRGB view decodes to 8 bits already and is left
// alone. Pure: takes VkFormat numbers, so the host test needs no Vulkan
#pragma once
enum { VKAM_ASTC_FIRST = 157, VKAM_ASTC_LAST = 184 };   // VK_FORMAT_ASTC_4x4_UNORM_BLOCK .. VK_FORMAT_ASTC_12x12_SRGB_BLOCK, UNORM and sRGB in turn
static inline int vka_astc_unorm8(int on, int fmt) { return on && fmt >= VKAM_ASTC_FIRST && fmt <= VKAM_ASTC_LAST && !((fmt - VKAM_ASTC_FIRST) & 1); }
