# Nintendo 64 – Nintendo Switch Online (`0100C9A00ECE6000`)

**3decker-NX:** imported from [seedds/nxnative](https://github.com/seedds/nxnative) (MIT), not yet tested here. seedds ran it on a Mac (Metal); nothing of it has run on a phone yet.

Update 4.2.0 (`v1769472`), Nintendo SDK 19.3.11. The app is Nintendo's Hovercraft N64 emulator with a Lua library interface, rendering with Vulkan.

## What it needs

- **Modules.** The profile loads `main` and `sdk`. `main` imports its `vk*` functions from `subsdk0` (NVIDIA's Vulkan driver), which is not loaded: the game goes through the guest Vulkan path (`guest_vulkan`), so the phone's driver answers its Vulkan calls and compiles its SPIR-V. The guest asks for a 2.65 GiB heap; `main` also has a 511 MiB BSS.
- **Title NROs.** The game has 71 title NROs inside zlib-compressed `.dtz` archives (one per N64 title) and the loose `libHovercraftJITPlugin.nro`, all matched to their NRR hashes by `dm/tools/nro_collect.py`. `l-classics-app.nrr` registers one more hash that no file holds: `nro_optional` lets the build go on without it.
- **JIT.** Hovercraft recompiles the N64 code at run time through `nn::jit`: the host's `dm/host/hle_jit.c` loads the JIT plugin alone (`loader.c` `nro_load_alone`), runs its entry points on the calling thread and gives it a read + write + execute code memory. `jit::Initialize` must return a success `Result`: `main` checks it and aborts otherwise. The library opens the JIT environment only after a title is selected.

## On Android, compared with seedds' Mac run

seedds' rendering fixes for this game (push descriptors, shader modules with several entry points, shaders inside the `.dtz` archives, scaled depth blits) are fixes to its Vulkan-to-Metal layer. Here the game's Vulkan goes to the phone's driver, which has these natively, so they are not ported. What the driver must have: `VK_KHR_push_descriptor` (Adreno and Turnip have it), and blits of `D24_UNORM_S8_UINT` depth-stencil images (scaling 960 × 720 to 320 × 240 in the Donkey Kong 64 opening).

## Status

Untested here: not prepared or booted on a phone yet. Players can prepare it and report with **Report this game**.

## Tested on

Nothing on Android yet. seedds' Mac run (Apple M6, macOS 27.2.1): the North American Donkey Kong 64 opening at 1920 × 1080 with audio, the Game 1 save screen at about 60 host presents per second.

## Builds

| Version | `main` build ID | SDK |
|---|---|---|
| 4.2.0 (`v1769472`) | `44efa84ee9c32b466ea27215d3d91dfd` | 19.3.11 |

## Open

- Not booted on a phone. To check first: the plugin's load (`jit::CreateJitEnvironment` line), the first `jit::GenerateCode` lines after a title is selected, and whether the code the plugin writes runs (a crash in the code memory is outside every module, so `addr2line` has no symbol for it).
- The plugin's output runs as it is, without the rewriter: seedds' Mac run of Donkey Kong 64 (the same native code, 23.3 MiB generated in 29 ms) shows it needs nothing from the rewriter there.
- Other catalogue titles, suspend points and multiplayer are untested in seedds too.
