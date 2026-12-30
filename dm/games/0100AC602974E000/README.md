# TANUKI: Pon's Summer (`0100AC602974E000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/35ad6782/dm/games/0100AC602974E000) (35ad6782, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: 23 minutes of play, 60 fps (30 here, as on the Switch).
>
> - Only the base game 1.0.28494.20.29 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `fps_target` is left out: nxnative's rule for it is not in this app, so the game keeps its own frame rate.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Base game 1.0.28494.20.29 (v0), SDK 21.4.7 (`sdk` build `ab3835b2a37b1916e296f27e82dd4e36`). Unity 6000.3.14f1 IL2CPP with FMOD, on NVN. Modules `main` (`dcbcc748362529f07cc06b69a654d6e3`), `subsdk0` (`92a5f1a1e8d50e4d05b2212f564bf226`, `NintendoSDK_movie`), and `sdk`. Standalone Mac `.app` playtested for 23 minutes (82,651 frames) at 60 fps with `0` `[RED]` lines, `0` steady audio underruns, and 5 atomic save commits; 30 vs 60 fps simulation-speed comparison, sustained `DM_ALIAS_SIZE=0x118000000` validation, `regress.py check`, and iOS validation remain open (provisional Mac profile).

## What it needs

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x1000000` | [`game.tsv`](game.tsv) | the NPDM declares 16 MB of system resource, enabling virtual address memory |
| 5 GB block: `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | Unity virtual address block (4.375 GB alias region) |
| `depth_mode zero` | [`game.tsv`](game.tsv) | the game calls `nvnDeviceSetDepthMode` with near = 0 |
| `fps_target 60` | [`game.tsv`](game.tsv) | unlocks 60 fps via Unity's internal-call table and `GfxDeviceNVN` vblank waiter (`unity_fps.py`, `hle_fpslock.c`) while offering 30 fps in the launcher |

## Memory

- 16 MB of system resource, no heap (`main` never sets one); Unity reserves and commits memory in the alias region.
- Measured on the Mac inside `DM_ALIAS_SIZE=0x118000000` during boot, park bench intro, and save creation: alias region mapped up to +3.75 GB / 4.38 GB; resident footprint 2,780 MiB at 60 fps.
- Measured on an 8 GB M1 during a 23-minute standalone `.app` playtest (82,651 frames, default 64 GB Mac alias region): resident footprint peaked at 3,626 MiB (settled 3,100–3,350 MiB), GPU allocated peaked at 1,269 MB, `0` memory-pressure warnings. Concurrently mapped alias memory stayed at 2.23–2.27 GB, though the Mac alias high-water offset reached +5.01 GB (worth verifying sustained gameplay inside `DM_ALIAS_SIZE=0x118000000` for iOS).

## Rendering

- All 24,885 / 24,885 Mac shaders translated on v0 (`shader_split.py`: 92 compute, 1 geometry, 12,398 pixel, 12,394 vertex) with 0 un-decoded bindings and 0 `[RED]` shader errors; update `v196608` (`1.0.28494.20.17`, `main` `d8441a00a02681804ee8b8f7b395c97e`) translated all 25,399 / 25,399 Mac shaders cleanly as well.
- Shaders are in UnityFS bundles under `Data/` (`shader_groups /Data/=data`). `romfs_marker` uses `Data/globalgamemanagers` (present in both v0 and `v196608`).
- `pso_manifest.tsv` is seeded with recorded pipelines from boot, title screen, intro, and the 23-minute Mac gameplay session.

## Frame rate

- The game sets `QualitySettings.vSyncCount` to 2 (30 fps) and caches `GfxDeviceNVN::m_VSyncCount` / `m_VSyncPeriod`. `unity_fps.py` discovers `UNITY_TARGET_FPS=0x768d690`, `UNITY_QS_*` at `[[0x79321c8]+0x20] + [[0x79321c8]+0x64] * 0x108 + 0x88`, `UNITY_NVN_VSYNC=0x7692398`, and `UNITY_NVN_PERIOD=0x76923a4` on v0 (and dynamically resolves the equivalent offsets on `v196608`).
- Measured on an M1 (8 GB) at `DM_FPS_TARGET=60`, docked 1080p upscaled to 1440p via MetalFX (23-minute playtest, 82,651 frames): frame time p50 16.62–16.70 ms (locked 60.0 fps), p95 16.82–17.39 ms outside scene loads, on-screen p99 16.67 ms (`300/300` holds in steady windows), GPU p50 5.62–8.67 ms (`p95` 7.74–14.57 ms), `0` `[RED]` lines, `0` audio underruns across 138 steady windows, and 5 atomic save commits.

## Found on this game

- Unity 6000.3 self-relative internal-call offset table, `smaddl` quality-level stride, and `GfxDeviceNVN` `m_VSyncCount` / `m_VSyncPeriod` updates: [Unity's vSyncCount and targetFrameRate, found through the internal-call table](https://github.com/seedds/nxnative/blob/35ad6782/docs/reference/frame-rate.md#unitys-vsynccount-and-targetframerate-found-through-the-internal-call-table).
- Unity 6000.3 `ALLOC_BUCKET` string passed in `x0` with runtime `boot.config` sizes (v0) and inlined constructor copying `"ALLOC_BUCKET\0"` via `ldr xT, [xD, #0]` + `ldur xT, [xD, #5]` (`v196608`): [Unity 2019's bucket allocator reserves 1 GB at once](https://github.com/seedds/nxnative/blob/35ad6782/docs/reference/memory.md#unity-2019s-bucket-allocator-reserves-1-gb-at-once).

## Mac route

Build with `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac-app`.
Advance through the title screen into the park bench intro, save creation (`run/save/0-0`), and active gameplay.

## Open

- Compare active gameplay simulation speed between `DM_FPS_TARGET=30` and `60`, and confirm sustained gameplay stays within `DM_ALIAS_SIZE=0x118000000`.
- Run `scripts/regress.py check` across affected local games before opening a PR.
- Validate on an iPhone or iPad (iOS).
