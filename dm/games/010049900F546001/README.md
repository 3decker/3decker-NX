# Super Mario 64 in Super Mario 3D All-Stars (`010049900F546001`)

**3decker-NX:** imported from [BananaNative](https://git.eden-emu.dev/moceure/BananaNative) `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here.

Program 1 of [Super Mario 3D All-Stars](../010049900F546000/README.md), update 1.1.4 (v393216), SDK 10.8.1. Modules `main` and `sdk`. Nintendo's N64 layer ("EmuAppNX64") on the Japanese Shindou ROM with English text patched in by Lua scripts: the MIPS code is recompiled to arm64 in an NRO (`rom/Stardust_JP/05_UNSMJ3.002.nro`, loaded with `nn::ro`), a precompiled block list goes through a JIT plugin (`nro/EmuSystemJITPlugin.nro`) under `nn::jit` (14 MB of code at boot, a few blocks in play), and it renders with Vulkan.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `guest_vulkan e96321640d68646035496a0a1f082422`, `baseline 4` | `game.tsv` | `main` imports its `vk*` functions from `subsdk0` (not loaded): the phone's driver answers them (guest Vulkan path), with the default gates of epoch 4 as Super Mario Galaxy |
| `nn::jit` | [`dm/host/hle_jit.c`](../../host/hle_jit.c) | the JIT plugin loaded alone and run on the calling thread, as for Nintendo 64 – Nintendo Switch Online |
| R4G4 twins and commands after `vkEndCommandBuffer` | [`vka_guest_fix.h`](../../gfx/vk_android/vka_guest_fix.h) | the game keeps N64 textures in linear R4G4 images, which neither phone driver samples, and records a barrier into a command buffer it has already ended (Qualcomm's driver crashed at boot on BananaNative). Both ported from BananaNative |
| 3.5 GB layout: `mem_reserve 0xe0000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0` | `game.tsv` | `main` sets a heap of the pool − 64 MB − 520 MB of bss, then cuts it into fixed heaps: with a smaller pool the last size goes negative and the boot crashes |

BananaNative's `program_of`, `launch_param` and `jit_key_data` / `jit_out_code` / `jit_route` keys are not read by this tree. The launcher program hands the game its 16-byte parameter (the language code and the volumes 1.12 and 2.24) through the launcher; started alone, without it, the game exits at boot.

## Status

On the Galaxy Z Fold6 (Adreno 750, Turnip Balemuni Apex v2; 1.5.7 and 1.5.8 test builds, report #127 of the reports repository) it crashed right after the launcher started it: SIGSEGV at pc 0, lr `libvulkan.so+0x2acb4`, in the guest's `vkCreateDevice`. The game makes its instance for Vulkan 1.0 with only `VK_EXT_debug_report`, `VK_KHR_surface` and `VK_NN_vi_surface`. Turnip answers Vulkan 1.1 core functions only on a 1.1 instance, so Android's loader keeps 0 for them: with `baseline 4` the host's `fp_vkCreateDevice` calls `vkGetPhysicalDeviceFeatures2` (`DM_VK_UBO_NONUNIFORM`) and jumps to 0. With `DM_VK_UBO_NONUNIFORM=0` (a test run on the same phone) the device is made and the next crash is the loader's own call of `vkGetPhysicalDeviceImageFormatProperties2` (lr `libvulkan.so+0x33570`, its surface format query); Kingdom Hearts (also 1.0) crashed there on Turnip on 2026-12-20 and ran on Qualcomm's driver. The host now makes such an instance for Vulkan 1.1 ([`vka_guest_layers.h`](../../gfx/vk_android/vka_guest_layers.h)). With that fix (1.5.8 test build, Balemuni) it played about 30 s at 30 fps and crashed in the driver: SIGSEGV reading 0x50 at `vulkan.freedreno.so+0xa3a4c4`, lr `main+0xf170`, the game's `vkUpdateDescriptorSets` (main+0xf16c, function main+0xf0b0) with `dstSet` 0. Each texture gets a combined image sampler set from one pool (made at main+0xb028: `flags` 0, `maxSets` 4096, 8 dynamic uniform buffers and 4096 samplers) at main+0xf08c, the result unchecked, and the game frees the set with the texture (`vkFreeDescriptorSets`, main+0xc55c…). Without `FREE_DESCRIPTOR_SET` in the pool's flags Turnip never takes a freed set back, so after 4096 textures the allocation fails and the set stays 0; Nintendo's driver takes it back. The host now makes every guest pool with that flag ([`vka_guest_pool.h`](../../gfx/vk_android/vka_guest_pool.h), `DM_VK_GUEST_POOL_FREE`). Not run on a phone yet.

Earlier: not prepared or run on a phone here. On BananaNative (AYN Thor, Qualcomm's driver and Turnip) it played at 30 fps: the Mario head, the file select, a new file through Peach's letter and Lakitu to the castle grounds.

## Controls

A closes text, B jumps, Y attacks; Plus starts at the head, Minus opens the launcher's pause page (an offline HTML page, not in this tree).
