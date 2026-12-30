# OMORI (`010014E017B14000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #599](https://github.com/davdxpx/peanuts-kits/pull/599) (58188501, by dusphorosia; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Galaxy Tab S9 with Turnip and with Qualcomm's driver, and Galaxy S24 FE (Xclipse 940): 12 to 13 minutes each, 60 fps.
>
> - Only the update 1.0.4 (`v262144`) is accepted.

Update 1.0.4 (`v262144`). Nintendo SDK 13.3.2, MP2 Games RPG Maker MV native runtime on NVN, and `NintendoSDK_movie` (`subsdk0`) for video playback. Modules: `main`, `subsdk0`, and `sdk`.

## Status

Current: plays at 60 fps on Adreno 740 (Turnip T30 and Qualcomm 512.676.1 system driver) and Xclipse 940 (RADV Mesa 27.0.0) with working saves, audio, menus, and gameplay, and no visual defects observed.

## Tested on

2026-12-30, Peanuts Native 0.2.3, update 1.0.4 (`v262144`, build ID `318E91DDED917C19DEE42932587DA4C4AD83CB68000000000000000000000000`):

| Device | Driver | Result |
|---|---|---|
| Samsung Galaxy Tab S9 (Snapdragon 8 Gen 2, Adreno 740, 8 GB, Android 17 / SDK 37) | Turnip 26.3.0-T30 (`Turnip_Adreno_Driver_T30_Mr_Purple_666_`) | 13.3 minutes (47,958 frames); steady 60.0 fps (frame p50 16.66 ms, p95 16.96 ms, GPU busy 1.2 ms), peak footprint 2,216 MiB, 2 save commits, 212,000 audio callbacks with 0 underruns, thermal status 0, 0 `[RED]` lines, no visual defects |
| Samsung Galaxy Tab S9 (Snapdragon 8 Gen 2, Adreno 740, 8 GB, Android 17 / SDK 37) | Qualcomm 512.676.1 (system driver) | 12.1 minutes (43,500 frames); steady 60.0 fps (frame p50 16.66 ms, p95 16.96 ms, on-screen p99 16.67 ms, GPU busy 3.1-3.7 ms), peak footprint 924 MiB, 192,000 audio callbacks, thermal status 0, 0 `[RED]` lines, no visual defects |
| Samsung Galaxy S24 FE (Exynos, Xclipse 940, Android 17 / SDK 37) | RADV Xclipse (`Mesa 27.0.0-devel-lto`, `git-1fb017bd6f`) | 12.0 minutes (42,600 frames); steady 60.0 fps (frame p50 16.66 ms, p95 17.27 ms, GPU busy 1.9-2.0 ms), peak footprint 1,251 MiB, 1 save commit, 356,000 audio callbacks with 0 underruns, thermal status 0, no visual defects (one startup `vk: timeline probe` warning on RADV) |

## Builds

| Version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|
| 1.0.4 (`v262144`) | `318e91dded917c19dee42932587da4c4` | `a8cb97803f7f442a3b6cce1c7cd4ee4a` | `357efc198e728cb5d55265aff304f03c` |

## What it needs

No code cuts or custom runtime overrides.

| Setting | Why |
|---|---|
| `mem_reserve 0x100000000`, `mem_alias 0x10000000` | survey layout for virtual address memory; 3.21 GiB application pool (`app_pool 0xCD500000`) |
| `sys_resource 0x0`, `address_space 39` | from the NPDM (0 MiB system resource, 39-bit address space) |
| `mem_used 0xB000000` | rewritten `main` + `subsdk0` + `sdk` take ~154 MiB; 176 MiB gives safe headroom |

## Shaders

16 shaders (8 vertex, 8 pixel): all precompiled GLSLC NVN shaders stored in `Assets.dat` (`shader_files.tsv`). Targeted split reads only `Assets.dat` and matches the full split byte for byte. All 17 translated SPIR-V modules pass `spirv-val --target-env vulkan1.3`.

## Open

- Base version 1.0.0 (`v0`) and full playthrough verification.
- `vk_pipelines.keys` seed export.
