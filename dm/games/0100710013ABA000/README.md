# Spelunky (`0100710013ABA000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/28db4acc/dm/games/0100710013ABA000) (28db4acc, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and the adventure mode, 60 fps.
>
> - Only the update 1.0.5 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.0.5 (v327680; base game v0), SDK 11.4.0. Custom 2D engine by Mossmouth and BlitWorks, FMOD audio via `AudioOut` (`OpenAudioOut`), on NVN. Modules `main` and `sdk` only. Brought up on the Mac; plays at steady 60 fps with sound.

On the Mac: Mossmouth and BlitWorks logos, title screen, menu, adventure mode gameplay at 60 fps with audio, 0 red lines.

## What it needs

The provisional profile's guesses held: no key needed changing.

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x0` | [`game.tsv`](game.tsv) | The NPDM declares no system resource (`IsVirtualAddressMemoryEnabled` is false). Linear heap allocation without virtual address regions |
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | 256 MB front + 256 MB alias + 256 MB stack + 3.25 GB heap region |
| `nvnDeviceApplyDeferredFinalizes` no-op | `dm/gfx/nvn/hle_nvn.c` | Called on device initialization by SDK 11.4 NVN runtime; safe no-op on Metal |
| `shader_groups /Data/=data` | `game.tsv` | Shaders in `Data/Shaders/NX/*.nvn` |

## Shaders

- **Current:** 34 shaders (17 vertex, 17 pixel) stored as standalone `.nvn` packages under `Data/Shaders/NX/` in RomFS.
- Extracted and translated by standard `shader_split.py` without requiring custom decrypters (unlike Spelunky 2's ChaCha20 assets).
- 100% compiled to MSL and bundled into the Metallib cache.

## Input

- Gamepad and keyboard supported.

## Found on this game

- **`nvnDeviceApplyDeferredFinalizes`:** NVN device finalization hook implemented as a semantic no-op on Metal: [nvnDeviceApplyDeferredFinalizes](https://github.com/seedds/nxnative/blob/28db4acc/docs/reference/rendering.md#nvndeviceapplydeferredfinalizes).
