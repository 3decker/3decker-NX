// 3DECKER-NX: the replay's readback header for shim_readback.cpp, by flavor. The Mali flavor (NX_VK_MALI) builds the Switch 1 replay from dm/gfx/vk_android_mali,
// whose readback is the older one: plain 8-bit formats only, no block classes, no vka_rb_result.block and no vka_rb_request.decode_blocks. There the block classes
// get values its picker never reports, so a request that asks for decoded blocks simply finds no block-compressed image (MISMATCH / NOT_FOUND, as before BC readback)
#pragma once
#ifdef NX_VK_MALI
#include "../../../gfx/vk_android_mali/vka_readback.h"
enum { VKA_RB_F_BC1 = 0x40, VKA_RB_F_BC2, VKA_RB_F_BC3, VKA_RB_F_BC4, VKA_RB_F_BC5 };
#define PN_RB_BLOCK(r) 0
#else
#include "../../../gfx/vk_android/vka_readback.h"
#define PN_RB_BLOCK(r) ((r)->block)
#endif
