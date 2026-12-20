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

Not prepared or run on a phone here yet. On BananaNative (AYN Thor, Qualcomm's driver and Turnip) it played at 30 fps: the Mario head, the file select, a new file through Peach's letter and Lakitu to the castle grounds.

## Controls

A closes text, B jumps, Y attacks; Plus starts at the head, Minus opens the launcher's pause page (an offline HTML page, not in this tree).
