// The swapchain's own images (vka_present.c, vka_guest.c): how many are asked for, and whether the driver's answer and an acquired index can be used. minImageCount is a minimum:
// the driver may make more, and Android's BufferQueue holds up to 64. The tables held 8 and the driver's answer was not looked at: on phones with a Mali-G57 it makes 10 or 12, so the first
// acquire of image 8 read past the tables and the app closed inside the driver (reports #7266, #6358, #1458, #1915, #2867, #4036).
// Plain numbers, no Vulkan header. Tested by dm/tools/tests/test_swapchain_images.py
#ifndef VKA_SWAPIMGS_H
#define VKA_SWAPIMGS_H
#include <stdint.h>

enum { VKA_SWAP_IMGS = 64 };   // Android's BufferQueue: NUM_BUFFER_SLOTS

// minImageCount for a surface that takes lo..hi images (hi 0: no maximum), never under three. forced (DM_VK_SWAP_IMAGES, 0 = off): at least that many
static inline uint32_t vka_swap_ask(uint32_t lo, uint32_t hi, int forced) {
    uint32_t n = forced > 0 ? (uint32_t)forced : 3;
    if (n < lo) n = lo;
    if (hi && n > hi) n = hi;
    return n > VKA_SWAP_IMGS ? VKA_SWAP_IMGS : n;
}
// vkGetSwapchainImagesKHR gave every image: VK_SUCCESS (VK_INCOMPLETE, 5, leaves some out) and a count the tables hold
static inline int vka_swap_all(int r, uint32_t n) { return r == 0 && n > 0 && n <= VKA_SWAP_IMGS; }
#endif
