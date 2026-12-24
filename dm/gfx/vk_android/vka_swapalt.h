#pragma once
// 3DECKER-NX: what the present tries when the driver refuses the swapchain, and how often it asks again. Reports #692 and #551 (Mali-G615, PanVK): vkCreateSwapchainKHR gave
// VK_ERROR_INVALID_EXTERNAL_HANDLE at every present for the whole run: a black screen with the game running underneath, and the same line in the log for ever.
// The driver refuses the window's buffer, whose layout Android picks from the format and the usage, so another usage or format may give one it takes (a guess: no log shows it yet).
// Plain numbers, no Vulkan header. Tested by dm/host/tests/t_android_swapalt.c
#include <stdint.h>

enum { VKSA_TRANSFER_DST = 0x2, VKSA_COLOR = 0x10,   // VkImageUsageFlagBits
       VKSA_RGB565 = 4, VKSA_RGBA8 = 37, VKSA_BGRA8 = 44, VKSA_A2B10G10R10 = 64,   // VkFormat
       VKSA_BAD_HANDLE = -1000072003, VKSA_BAD_FORMAT = -11, VKSA_INIT = -3, VKSA_UNKNOWN = -13,   // VkResult
       VKSA_MAX = 6, VKSA_QUICK = 3, VKSA_WAIT_MAX_S = 30 };
typedef struct { uint32_t format, usage; } vksa_try;

// The errors another usage or format may help with. A lost surface or device, a window in use or no memory: asking for something else changes nothing
static inline int vksa_retryable(int r) { return r == VKSA_BAD_HANDLE || r == VKSA_BAD_FORMAT || r == VKSA_INIT || r == VKSA_UNKNOWN; }
// The errors that say the driver does not take this window's buffers (the player is told once every try gave one of them)
static inline int vksa_refusal(int r) { return r == VKSA_BAD_HANDLE || r == VKSA_BAD_FORMAT; }

// The tries in order: the usual one (out[0]); the same format without transfers (the picture is then drawn, not blitted); the other UNORM formats among the n the surface lists.
// sRGB formats are left out: a blit into one would change the colours. Returns how many
static inline int vksa_tries(uint32_t pick, const uint32_t *listed, int n, vksa_try out[VKSA_MAX]) {
    static const uint32_t other[] = {VKSA_RGBA8, VKSA_BGRA8, VKSA_A2B10G10R10, VKSA_RGB565};
    int k = 0;
    out[k++] = (vksa_try){pick, VKSA_TRANSFER_DST | VKSA_COLOR};
    out[k++] = (vksa_try){pick, VKSA_COLOR};
    for (int o = 0; o < 4; o++) for (int i = 0; i < n; i++)
        if (listed[i] == other[o] && other[o] != pick) { out[k++] = (vksa_try){other[o], VKSA_TRANSFER_DST | VKSA_COLOR}; break; }
    return k;
}

// Failures in a row: the first VKSA_QUICK are tried again at the next present (a window that is just changing), then after 1, 2, 4 ... VKSA_WAIT_MAX_S seconds
typedef struct { int fails; uint64_t next_ns; } vksa_wait;
static inline int vksa_may(const vksa_wait *w, uint64_t now) { return w->fails < VKSA_QUICK || now >= w->next_ns; }
static inline void vksa_failed(vksa_wait *w, uint64_t now) {
    if (w->fails < 1000) w->fails++;
    if (w->fails < VKSA_QUICK) return;
    int e = w->fails - VKSA_QUICK; uint64_t s = e >= 5 ? VKSA_WAIT_MAX_S : 1ull << e;
    w->next_ns = now + s * 1000000000ull;
}
