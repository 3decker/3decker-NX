// The guest's instance layers less the Switch's own VK_LAYER_NN_* (dm/gfx/vk_android/vka_guest_layers.h): Super Mario 3D All-Stars' Super Mario Sunshine asks for
// VK_LAYER_NN_vi_swapchain, which Android's loader refuses with VK_ERROR_LAYER_NOT_PRESENT; any other layer is passed on in its order.
#include "../../gfx/vk_android/vka_guest_layers.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    int checks = 0;
    const char *out[4];
    const char *sunshine[] = {"VK_LAYER_NN_vi_swapchain"};
    assert(guest_layers_keep(sunshine, 1, out) == 0); checks++;
    const char *mixed[] = {"VK_LAYER_KHRONOS_validation", "VK_LAYER_NN_vi_swapchain", "VK_LAYER_NN_other", "VK_LAYER_NNX"};
    assert(guest_layers_keep(mixed, 4, out) == 2); checks++;
    assert(!strcmp(out[0], "VK_LAYER_KHRONOS_validation") && !strcmp(out[1], "VK_LAYER_NNX")); checks++;
    assert(guest_layers_keep(NULL, 3, out) == 0); checks++;
    const char *none[] = {NULL};
    assert(guest_layers_keep(none, 1, out) == 1 && out[0] == NULL); checks++;   // a null name is the loader's to refuse
    printf("t_vk_layers: %d checks passed\n", checks);
    return 0;
}
