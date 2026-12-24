// 3DECKER-NX: the dispatches that wait for their pipeline however long it takes (DM_VK_CS_KEEP; vka_draw.c vka_dispatch), pure logic, free of Vulkan so
// dm/host/tests/t_android_cskeep.c can check it. With DM_VK_CS_ASYNC a dispatch whose pipeline is not made within DM_VK_CS_WAIT_MS is skipped. A single invocation that writes a
// buffer is how a game starts counters and the arguments of a later indirect draw or dispatch: skipped, the GPU reads what the memory held before. Princess Peach: Showtime!
// lost the device so in its opening scene with an empty pipeline cache (Switch 1 engine: vka_psosync.h, peanuts-native #3564 / #3822, Filip722; Unravel Two, #3098)
#ifndef VKA_CSKEEP_H
#define VKA_CSKEEP_H
#include <stdint.h>
#include "../nvn/dmsh_abi_vk.h"
static inline int vkck_single_writer(const dmsh_vk_entry *e, const dmsh_vk_bind *b, int x, int y, int z, uint64_t indirect) {
    enum { STORAGE_TEXEL_BUFFER = 5 };   // VkDescriptorType, as stored in dmsh_vk_bind.desc
    if (indirect || x != 1 || y != 1 || z != 1 || e->local[0] != 1 || e->local[1] != 1 || e->local[2] != 1) return 0;   // (indirect: its group counts live on the GPU)
    for (unsigned i = 0; i < e->bind_count; i++)
        if ((b[i].kind == DMSH_VK_KIND_SBUF || b[i].kind == DMSH_VK_KIND_SBUF_UBO || b[i].desc == STORAGE_TEXEL_BUFFER) && (b[i].flags & DMSH_VK_BF_RW)) return 1;
    return 0;
}
#endif
