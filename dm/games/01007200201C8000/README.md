# Stella of The End (`01007200201C8000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01007200201C8000) (0918ce1a, by seedds, zynilver; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening movies, dialogue, menus and sound, and on an iPad Air M2.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - Added here (`movie_frame_rate on`): its player divides by the frame-rate of the movie's output format (nxnative gives it to every game).

Key / Visual Arts visual novel, SDK 18.3.2, base game 1.0.0 (v0). Luca System engine on NVN. Modules `main`, `subsdk0` (NintendoSDK_movie 18.3.2), and `sdk` (nnSdk 18.3.2). Verified by the contributor on Apple Silicon Mac (M4 Max, macOS 27.2) and iPad Air M2 (iPadOS 27.2): opening movies, dialogue, backlog, menus, and audio all run cleanly.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0xe0000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | 2816 MB heap region matching the NPDM memory pool and Luca System requirements |
| `sys_resource 0x0` | [`game.tsv`](game.tsv) | the NPDM declares no system resource (virtual address memory is disabled) |
| `romfs_marker image/BGCG.PAK` | [`game.tsv`](game.tsv) | RomFS marker file |
| `zip_store .pak:.webm:.metallib` | [`game.tsv`](game.tsv) | store uncompressed video and pak resources |

No custom rewriter patches (`patches.py`) required.

## Files and shaders

- RomFS: 35 files (33 `.pak` archives including `image/BGCG.PAK`, and 2 `.webm` files in `/movie/`).
- Shaders: 52 BNSH shaders inside `/SHADER.PAK` (41 pixel shaders, 11 vertex shaders), translated into Metal libraries via `dmsh_build.py`.

## Found on this game

- [Output format includes `frame-rate`](https://github.com/seedds/nxnative/blob/main/docs/reference/movies.md#output-format-includes-frame-rate): Luca System's `MoviePlayer::Play` reads `frame-rate` from `GetOutputFormat`'s `MediaData` and divides by it; unset (`0`) froze playback on frame 1.
- Also independently reproduced three general host/NVN fixes that landed on `main` via other titles: [reverse `DT_INIT` module order](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#module-initializers-run-dependencies-first), [linear `WriteTexels` for `LINEAR_RENDER_TARGET`](https://github.com/seedds/nxnative/blob/main/docs/reference/nvn-objects.md#writetexels-into-a-linear-texture-dropped-the-write), and [single-stage programs bound with `0x1f`](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#single-stage-programs-bound-with-every-graphics-bit).

## Open

- Additional iOS validation.
