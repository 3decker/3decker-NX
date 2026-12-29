// 3DECKER-NX: GPU breadcrumbs of the Switch 1 engines (vka_crumb_gpu.c), the levels 2 and 3 of DM_VK_BREADCRUMB. The same file in vk_android and vk_android_mali
#ifndef VKA_CRUMB_GPU_H
#define VKA_CRUMB_GPU_H
#include <stddef.h>
#include <stdint.h>
#include "vka_gkey.h"

extern int g_vka_crumb_gpu;   // 0 off, 2: render passes, dispatches and copies; 3: each draw too

int vka_crumb_gpu_want(void);           // before the device is made: whether the switch asks for them (VK_AMD_buffer_marker is enabled only then)
void vka_crumb_gpu_init(int marker);    // vka_dev.c, before the encoder takes the vk table; marker: the extension is on. Off: nothing is wrapped
void vka_crumb_gpu_report(void);        // vka_dev.c hang_declare: how far the GPU got
void vka_crumb_gpu_crash(void (*out)(const char *line, size_t n));   // the same in a signal handler (vka_exec.c gpu_state): whole lines, no lock and no memory taken
void vka_crumb_gpu_pipe(VkPipeline p, const uint64_t key[8], const vka_gkey *k);   // which shaders a game's pipeline is made from, by NVN stage; k: a graphics pipeline's state, or NULL

// sh: the draw's or the dispatch's shaders (vka_shader *[8])
#define VKA_CRUMB_PIPE(p, sh, k) do { if (__builtin_expect(g_vka_crumb_gpu, 0)) { uint64_t cg_[8]; for (int i_ = 0; i_ < 8; i_++) cg_[i_] = (sh)[i_] ? (sh)[i_]->key : 0; vka_crumb_gpu_pipe(p, cg_, k); } } while (0)
#endif
