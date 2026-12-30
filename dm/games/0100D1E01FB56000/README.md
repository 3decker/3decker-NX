# Pipistrello and the Cursed Yoyo (`0100D1E01FB56000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/f2eae858/dm/games/0100D1E01FB56000) (f2eae858, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening and the first rooms, 60 fps, with a few streaks on the picture.
>
> - Only the update 2.2 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Version 2.2 (`v262144` over `v0`), SDK 21.4.7 (`sdk` build `ab3835b2a37b1916e296f27e82dd4e36`). Unity 6000.0.67f1 IL2CPP with FMOD, on NVN. Modules `main` (`9c30eec6b17af1c471090d319d61be46`), `subsdk0` (`92a5f1a1e8d50e4d05b2212f564bf226`, `NintendoSDK_movie`), and `sdk`. Provisional Mac profile (Mac `.app` `874.1 MB`, built on an M1 8 GB; no IPA built yet, iOS untested). Plays on the Mac at native 60 fps (`present interval 1`, 1920×1080) with `0` `[RED]` lines, working controls, audio, and atomic saves through the title menu, opening cutscene, and early rooms; intermittent single-frame diagonal polygon streaks remain open under cold compiles and room-load hitches (see [Open](#open)).

## What it needs

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x1000000` | [`game.tsv`](game.tsv) | the NPDM declares 16 MB of system resource, enabling virtual address memory |
| 5 GB block: `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | Unity virtual address block (4.375 GB alias region) |
| `depth_mode zero` | [`game.tsv`](game.tsv) | the game calls `nvnDeviceSetDepthMode` with near = 0 |

## Memory

- No heap (`main` never sets one); Unity reserves and commits memory in the alias region (`unity_bucket.py` reports runtime sizes, no cut).
- 57-second Mac boot run inside `DM_ALIAS_SIZE=0x118000000` (3,308 frames): alias mapped up to `+3.42 GB / 4.38 GB` (`2.01 GB` concurrently mapped in the `3.21 GB` pool); resident `2,407 MB`, GPU allocated `1,471 MB`, `0` memory-pressure warnings.
- Initial Mac `.app` playtest (9,600 frames, ~2.7 min): resident `2,691 MB`, `0` memory-pressure warnings, `0` steady audio underruns, `2` atomic saves.
- Rebased `de4ca24d` warm Mac `.app` playtest (11,100+ frames, ~3 min): resident `2,539 MB`, GPU allocated `1,517 MB`, `0` memory-pressure warnings.
- Extended Mac `.app` playtest to the city area (`87,300+` frames, ~24 min, `DM_NVN_PRESENT_FINISH=1`): resident `2,780 MB`, GPU allocated `1,542 MB`, `0` memory-pressure warnings, `0` `[RED]` lines.

## Rendering

- All 3,605 / 3,605 Mac shaders translated (`shader_split.py`: 116 compute, 1 geometry, 1,746 pixel, 1,742 vertex) with `0` failures; `applegpu_g13g` pipeline archive `65.5 MB` (shader chain `3b559c4b8d80`).
- Shaders are in UnityFS bundles under `Data/` (`shader_groups /Data/=data`).
- `pso_manifest.tsv` is seeded with `67` rows (`50` shaders, `16` render pipelines, `1` compute pipeline) covering the menu, opening, early rooms, and city area.

## Frame rate

- Native 60 fps (`present interval 1`). `unity_fps.py` discovers `targetFrameRate` at `main+0x60c9520` and `QualitySettings.vSyncCount` at `[[main+0x63dd258]+0x20] + [[main+0x63dd258]+0x64] * 0x100 + 0x88`.
- 57-second boot run (3,308 frames): frame p50 `16.42 ms` (`60.0 fps`), GPU p50 `6.17 ms` / p95 `9.43 ms`.
- Initial `.app` playtest (9,600 frames): frame p50 `16.64 ms` / p95 `17.32 ms`, GPU p50 `4.84 ms`.
- Rebased `de4ca24d` warm `.app` playtest (11,100+ frames): frame p50 `16.65 ms` / p95 `17.06 ms` (`60.0 fps`, `0` dropped frames), NVN submit+present p50 `1.23 ms`, GPU p50 `6.56 ms` / p95 `8.90 ms`, CPU `0.09 W`.
- Extended `.app` playtest to the city area (`87,300+` frames, `DM_NVN_PRESENT_FINISH=1`): frame p50 `16.65–16.84 ms` / p95 `18.3–18.7 ms`, GPU p50 `5.79–7.14 ms`.

## Mac route

- Build: `python3 scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac-app` (produces `Pipistrello and the Cursed Yoyo.app`, `874.1 MB`).
- Scene route: launch the `.app` from Finder (or with `DM_LAUNCHER=0`), wait through the splash logos to the title screen, select a save slot (`New Game` / `Continue`) with `A` / `Enter` to enter the opening cutscene, then advance dialogue to reach playable rooms and the city area (move with left stick / WASD, yoyo attack and interact with face buttons). Use `Cmd+Q` to exit cleanly.

## Open

- **Intermittent single-frame diagonal polygon streaks (macOS, M1 8 GB):**
  - **Observed behavior:** Reproduces reliably on cold launches (especially with `DM_PSO_HYBRID=0`, where even the title menu streaks), rarely during room transitions, and **returned in the city area during an 87,300-frame (~24 min) playtest even with `DM_NVN_PRESENT_FINISH=1` active via `env.txt` and `0` pipeline compiles after frame 900**. The earlier 11,100-frame (~3 min) warm `.app` run in the opening/early rooms showed `0` streaks; the initial 9,600-frame `.app` playtest showed `1` glitch once pipelines were cached; a warm `DM_PSO_PULL_ALL=1` `.app` run (`40,000+` pulling draws) was clean except brief flashes when changing rooms.
  - **Controlled cold `.app` A/B checks (`DM_PSO_HYBRID=0` menu/opening repro, `de4ca24d`):**
    - Still reproduces: `DM_PSO_HYBRID=0` alone (streaks even in the title menu); waiting only for host Metal encoding at present without waiting for the GPU (`DM_TEST_ENCODE_FINISH=1` probe); `DM_NVN_UB_DEFER=0` + `DM_NVN_UB_LAZY=0` + `DM_NVN_ARENA_SHARE=0` (worse); `DM_NVN_END_ALIAS=1` + `DM_NVN_CUT=0` + `DM_PRESENT_UPSCALE=off` (menu heavily broken).
    - Cleared the cold menu/opening repro (but did **not** eliminate streaks in the city area): `DM_NVN_PRESENT_FINISH=1`.
  - **Earlier raw `dmhost` A/B checks:** `DM_NVN_DISPATCH_BARRIER=full` + `DM_NVN_VBUF_CACHE=0` + `DM_NVN_FAST_WAKE=0` still glitched; synchronous `WindowAcquireTexture` wait still glitched.
  - **Sync & buffer diagnostics:** Unity 6000 uses a 3-frame sync ring (`UnityGfxDeviceWorker` waits on `F[N-2]`, `GfxDeviceNvn.GPUEndFrame` waits on `F[N-1]`, `0` timeouts). Hashing every bound vertex and index buffer between Metal encode and GPU completion across `1,800` frames (`DM_NVN_VBUF_CACHE=0`) showed `0` mutations; vertex-stage UBO mutations matched normal same-submission `OP_UPDATE_UB` copies.
- Run Apple-silicon GPU tests (`make -C dm/gfx/tests GAME=0100D1E01FB56000 run`) if needed before upstream PR.
- Validate on an iPhone or iPad (iOS).
