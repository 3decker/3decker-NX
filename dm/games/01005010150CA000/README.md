# Vagante (`01005010150CA000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/7b8c12c3/dm/games/01005010150CA000) (7b8c12c3, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: its shaders translated and the game started.
>
> - Only the update 1.1.1 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

The [profile](game.tsv) registers Switch updates 1.0.2 (`v131072`, Nintendo SDK 11.4.3) and 1.1.1 (`v327680`, Nintendo SDK 15.3.2), and packages 1.1.1 by default. It runs Nuke Nine's custom C++ engine with NVN graphics (API 55.15, near=0 depth mode) and `nn::audio` AudioRenderer (8-channel sink). It loads `main` and `sdk`. The rewriter uses its shared rules without per-build cuts.

## Shaders

`main` embeds 4 GLSLC compiler outputs (`0x19866891` magic): 1 vertex shader and 3 pixel shaders. `shader_split.py` extracts all 4 stages directly from `main`, and `dmsh_build.py` translates and compiles every stage cleanly with 0 failures and 0 unbounded `c1` shaders on both 1.0.2 and 1.1.1.

## Address space

The NPDM declares 0 MB of system resource (`IsVirtualAddressMemoryEnabled` is false), and `main` has 563.4 MiB of `.bss`. The 4 GiB layout (`mem_reserve 0xe0000000`, 2.75 GiB heap region) satisfies the 2.59 GiB startup heap request. Across a 25-minute Mac gameplay session on 1.0.2 (89,480 frames), memory stayed flat from frame 1,500 (1,641 MB resident, 408 MB GPU allocated) to frame 89,100 (1,646 MB resident, 393 MB GPU allocated), with 0 leaked pools and 0 dangling finalized textures.

## Found on this game

- [nnMain reads argc and argv from x0 and x1](https://github.com/seedds/nxnative/blob/7b8c12c3/docs/reference/services.md#nnmain-reads-argc-and-argv-from-x0-and-x1): `main+0x31d8a0` (1.0.2) saves `w0` as `argc` and `x1` as `argv` and parses `--generate-vra` when `argc >= 2`. Calling `nnMain` as a 0-argument function left `req("nnMain")` in `x0` and crashed in `sdk` `strlen` (`sdk+0x55f86c`). Fixed generally in `dm/host/main.c` by passing `(g_argc, g_argv)`.

## Mac gameplay test

- **1.0.2 (`v131072`):** Playtested for 25 minutes (89,480 frames) in the packaged Mac app on Apple M1 with macOS 26.6.2 (25G83) and Xcode 27.2 (27B52) at 1920×1080: 59.6–60.0 fps (`p50` 16.67 ms, `p95` 17.0 ms, `GPU p50` 2.7–3.5 ms, CPU 27–31% of one core, 0 thread demotions), 298,000 `AudioRenderer` callbacks with 0 underruns (`audren` mean 0.05 ms / max 0.12 ms), 10 atomic save commits (20 writes), 0 `[RED]` diagnostics, 0 unimplemented stubs, and clean exit (`0`). Opening online/NEX multiplayer (`p2p_list`) shows expected error `2162-0001` and returns cleanly to the menu.
- **1.1.1 (`v327680`):** Smoke-tested on the same Mac at 1920×1080 (SDK 15.3.2, `AudioRenderSystem` SDK 16 layout): 60.0 fps (`p50` 16.67 ms, `p95` 16.71 ms, 1,370 MB resident / 324 MB GPU), 0 `[RED]` diagnostics, 0 unimplemented stubs.
- **Open:** longer playthrough on 1.1.1, iOS build/device validation, online/LAN multiplayer, and the standalone base build (`v0`).
