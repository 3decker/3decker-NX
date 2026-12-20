# Super Mario 3D All-Stars (`010049900F546000`)

**3decker-NX:** imported from [BananaNative](https://git.eden-emu.dev/moceure/BananaNative) `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here.

Update 1.1.4 (v393216), SDK 10.8.1. One game of four programs, as on the cartridge: this profile is program 0, the launcher (the menu and the soundtrack player: sead / agl / gsys with NintendoWare layouts on NVN, the opening and each tile's artwork as H.264 movies through the SDK's movie library in `subsdk0`). It starts the games with `oe::ExecuteProgram`, each in a new process through the launcher ([`hle_oe.c`](../../host/hle_oe.c)).

| Program | What it is | Here |
|---|---|---|
| 0, the launcher (this profile) | NVN, SDK 10.8.1 | NVN shaders from the shader tables BananaNative made (`shader_map.tsv`, 3,900 keys) |
| 1, [Super Mario 64](../010049900F546001/README.md) | Nintendo's N64 layer: recompiled MIPS in an NRO, the rest through a JIT plugin under `nn::jit`, on Vulkan | guest Vulkan, the host's `nn::jit` |
| 2, [Super Mario Sunshine](../010049900F546002/README.md) | NERD's Hagi GameCube layer: recompiled PowerPC in an LZ4-packed NRO, on Vulkan with shaders generated at run time | guest Vulkan |
| 3, Super Mario Galaxy | the Wii game built for **32-bit ARM** (its NPDM's 64-bit flag clear) | no profile: its tile starts nothing. [Super Mario Galaxy](../010099C022B96000/README.md), the later 64-bit release, has its own |

## What it needs

| Setting | Where | Why |
|---|---|---|
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0` | `game.tsv` | `main` sets a heap of the pool − 64 MB |
| `modules main subsdk0 sdk` | `game.tsv` | `subsdk0` plays the menu's movies |
| `render_cond on` | `game.tsv` | the menu wraps its clears in conditional rendering; without evaluating it every frame is black (the default here too) |
| the extension font's rings | [`dm/tools/make_ext_font.py`](../../tools/make_ext_font.py) | the launcher takes U+E06B as its font's alternate character at boot without a null check (`main+0x63780` on 1.1.4): the stand-in draws a ring for every code point of U+E000-E1FF it has no icon for (also from BananaNative) |

BananaNative's `programs` key (`1=010049900F546001 2=010049900F546002`) is not read by this tree: each program is a profile of its own title ID, as Kingdom Hearts HD 1.5+2.5 ReMIX's and SONIC X SHADOW GENERATIONS'.

## Status

Not prepared or run on a phone here yet. On BananaNative (AYN Thor, Adreno 740, Qualcomm's driver and Turnip v27.0.0-R3) the launcher plays at 60 fps (the opening movie, the title, the menu with its movies and the soundtrack) and hands off to Super Mario 64 and Sunshine from a complete pack.

## Open

- The offline HTML page each game's pause menu opens (`web::ShowOfflineHtmlPage`) is not in this tree.
