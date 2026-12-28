# FAST RMX (`01009510001CA000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #155](https://github.com/davdxpx/peanuts-kits/pull/155) (a1efee1b, by anlondon; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Redmi K80 (Snapdragon 8 Gen 3), Turnip.
>
> - Only the base game 1.0 (`v0`) is accepted, with no update.
> - The shader reader it needs (`SHDR` objects in `SHN!` files, `shader_split.py` `shn_nx1`) is here since 2.0.1, after [peanuts-native #3805](https://github.com/igawa6/peanuts-native/pull/3805); before, Prepare could not find its shaders. Checked on made-up files only.
> - The option `DM_AUDREN_PCM_END` (on by default) plays its music buffers to their end, from the same pull request.
> - **Still missing here:** that pull request's rectangle textures (a rewrite of every shader that samples one), so the lights, the asphalt and the water may look wrong.

Base game 1.0 (v0), Shin'en Multimedia's engine (`cengine`), SDK 1.3.1, NVN with precompiled Maxwell shaders stored in `SHN!` containers (`.shdr` and `.w3d`).

**Status (current): playable on Android.** Requires the companion engine PR in `igawa6/peanuts-native` (Switch 1 `SHDR` extraction, `NVN_TEXTURE_TARGET_RECTANGLE` UV normalization, duplicate colour slot guard, `level_child` view mip clamping/aliasing, and short-size stereo PCM16 `audren` compatibility).

## Tested on

- **Device**: Xiaomi 24117RK2CC (Redmi K80, Snapdragon 8 Gen 3 / Adreno 750, 10.8 GiB RAM, Android 15 / SDK 35)
- **Driver**: `Turnip-v26.1.0-R4` (Mesa 26.1.0-devel git-1e1d8931c7, Vulkan 1.4.344)
- **Build ID**: `C0F68FCCBDA04BB5` (`main` `c0f68fccbda04bb533c11808e1c53607`)
- **Playtest**: 10m 20s (620s) continuous play across Silicon Cup (3 full races, podium, unlocks, menu); player control verified
- **Performance**: 56.9 fps avg (median 58.7 fps, 1% low 33.1 fps, frame time p50 16.98 ms / p95 22.67 ms / worst 115.95 ms, 9 stutters), 7.0 W avg (1.2 Wh), SoC peak 84 C
- **Memory**: process footprint 757 / 936 / 1008 MiB; GPU memory 467 / 1145 / 1347 MiB
- **Audio**: music, announcer, and SFX play at normal speed without crackling
- **Visuals**: lighting, track layers, logo outline bloom, rain/lightning, and spotlights render cleanly

## Builds

| Module | Build ID |
|---|---|
| `main` | `c0f68fccbda04bb533c11808e1c53607` |
| `subsdk0` | `fb6cf575030b172de196a929241cac7f` |
| `subsdk1` | `ddbe650b7be4dfb68e68b33b7823d43c` |
| `subsdk2` | `9f841a6521ca02a184ce694c3e242519` |
| `subsdk3` | `3612d66d30dbd18d6cce211138c88eec` |
| `subsdk4` | `8a052b6dfd9b1515a85882ad8699869d` |
| `sdk` | `9f841a6521ca02a184ce694c3e242519` |

## Open

- Qualcomm system driver was not tested on this final run.
- `Mesa Turnip Gen8 v26` is incompatible with Adreno 750 (`vkAcquireNextImageKHR -1000072003`).
- Memory rows in `game.tsv` use conservative defaults (observed peak footprint 1008 MiB).
- Red log lines seen at startup: `nvnDeviceWaitForError` (×2) and `SVC 0x15` (×1); neither affects gameplay.
