# Super Mario Sunshine in Super Mario 3D All-Stars (`010049900F546002`)

**3decker-NX:** imported from [BananaNative](https://git.eden-emu.dev/moceure/BananaNative) `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here.

Program 2 of [Super Mario 3D All-Stars](../010049900F546000/README.md), update 1.1.4 (v393216), SDK 9.5.1. Modules `main`, `subsdk0` (the movie library) and `sdk`. NERD's Hagi layer, as in [Super Mario Galaxy](../010099C022B96000/README.md): the GameCube's PowerPC code recompiled to arm64 in an LZ4-packed NRO (`data/gekko/MarioSunshine/nx/MarioSunshine.nrolz`, which Hagi unpacks and loads with `nn::ro`), rendering with Vulkan and GX shaders generated at run time (`vk_capture.tsv`: the keys of the 1,154 modules upstream captured).

## What it needs

| Setting | Where | Why |
|---|---|---|
| `guest_vulkan b21e3733e11d6fcf1a8d57ce51bef4a5`, `baseline 4` | `game.tsv` | the guest Vulkan path, with the default gates of epoch 4 as Super Mario Galaxy (array strides on struct members, uniform block arrays marked NonUniform, the surface caps) |
| scaled vertex formats converted, query ranges cut to their pool | [`vka_guest_fix.h`](../../gfx/vk_android/vka_guest_fix.h), [`vka_guest_vin.c`](../../gfx/vk_android/vka_guest_vin.c) | Qualcomm's driver fetches no `*_USCALED` / `*_SSCALED` vertex format (every GX draw read nothing on BananaNative), and Hagi resets query ranges past its occlusion pool (a crash in Qualcomm's `vkCmdResetQueryPool` about 20 s into play). Both ported from BananaNative; Turnip fetches the scaled formats, so there nothing is converted |
| 6 GB layout: `mem_reserve 0x180000000`, `mem_alias 0x110000000`, `mem_stack 0x10000000`, `app_pool 0x50000000`, `sys_resource 0x800000` | `game.tsv` | Hagi reserves a 4 GB + 2 MB region for the GameCube memory and a region for its coroutine stacks |
| coroutine stack region 1 GB → 64 MB | [`patches.tsv`](patches.tsv), `main` build `b21e3733…` | both regions then end before +4.25 GB of the alias region (BananaNative measured under 2 MB of stacks in play); 1.1.4 is the last update |
| `pad_layout full`, `op_mode handheld` | `game.tsv` | as Galaxy: a 3D pad, and Hagi's pointer on the touch screen in handheld mode |

BananaNative's `program_of` and `launch_param` keys are not read by this tree. The launcher program hands the game its 16-byte parameter (the language code and the volumes 0.5 and 1) through the launcher; started alone, without it, the game exits at boot.

## Status

Not prepared or run on a phone here yet. On BananaNative (AYN Thor, Qualcomm's driver and Turnip v27.0.0-R3) it played at 30 fps: the opening, the file select, the plane scene and control at Delfino Airstrip.

2026-12-21, Galaxy Z Fold6 (1.5.7 test build), started from the launcher: crashed a few seconds after `nnMain` (SIGSEGV reading 0 at sdk+0x140784, nn::applet's GetLibraryAppletLaunchableEvent helper reading `am::GetSelfController()`, from `CreateLibraryApplet` ← `web::OfflineWebSession::Start`). Hagi's `StardustMenu` loads the pause menu as an offline web page at boot (`launcher_pause_menu.htdocs/html/<language>/index.html?game=sunshine&camera_h=…`) and shows it with content messages; the host has no applet proxy and no browser. [`hle_web_session.c`](../../host/hle_web_session.c) takes the session over: the page counts as loaded and ends at once on the query it was started with, so the pause button goes straight back to the game with the settings unchanged (no menu, no "return to launcher"). The same run's `vkCreateInstance` failed with -6: the game asks for `VK_LAYER_NN_vi_swapchain`, which the guest Vulkan path now leaves out ([`vka_guest_layers.h`](../../gfx/vk_android/vka_guest_layers.h)). Both untested on the phone.

## Open

- On Qualcomm's driver, Peach's dress, Mario's cap and the plane can look partly see-through at Delfino Airstrip; a later dual-source blending rewrite (`vkg_spv_dual`) is not ported here.
- Super Mario Galaxy here needs `core_preempt lock_always` (Hagi's GX FIFO pointer raced between its threads); Sunshine runs on the same layer and may need it too if it crashes in GX code.
