# Rune Factory: Guardians of Azuma (`01003AF0200B0000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 945d5fd; by rospec14, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 9 reports of 4 or 5 stars from 7 device models** (Adreno 740, Adreno 750, Adreno 840, Adreno 735, Adreno 825, Adreno 850), app 1.8.0 to 2.1.4. The longest run is of 111 minutes. The last 8: #927, #2560, #2720, #4804, #5859, #5879, #7236, #7791.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 4 reports**: 2 that it closed or got stuck, 2 that it could not be prepared. 3 device models sent only problems.

## Status

- Unreal Engine, Nintendo SDK 18, NVN.
- Builds: 1.1.4 (`v589824`). The preparation takes these versions only.
- Reported there as **experimental**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `gpu_tick_rate`: GPU timestamps count at 614.4 MHz here for every game.

## From the source profile (another app)

### Game version

- Update 1.1.4 (v589824), with the downloadable content installed. Other versions are untested.

### Frame rate

- **Handheld mode and the game's 30 fps setting are highly recommended on mid-range devices** (such as the Odin 2,
  Snapdragon 8 Gen 2). With them and nx2android's `DM_GPU_TURBO=1` (3decker-NX has no such switch), Spring Village holds 30 fps: about 29 ms of GPU
  work a frame, frame work p50 28.9 ms and p95 29.3 ms, no long frames.
- Docked: in the Spring Village shrine courtyard the Odin 2 now holds 30 fps at the full 1920x1080 (frame time p50 about
  33.5 ms, p95 38-40 ms; GPU time p95 about 33-35 ms). Earlier builds measured 21-25 fps there. The game is still close to
  GPU-bound in Docked mode, so heavier scenes can drop below 30 fps.
- `DM_VK_X_FENCES=1` stops the CPU from waiting for the GPU on every submission (on Turnip, a submission that signals the
  timeline semaphore blocks until the previous one finishes). Title scene, Docked: 18.3 ms to 0.2 ms of submit time and
  25.9 ms to 19.7 ms of frame work a frame. In Spring Village the frame time now follows the GPU time (about 39 ms against
  about 35 ms), so the play still feels slow there.
- For smoother play, a Snapdragon 8 Gen 3 or newer is recommended. On the Odin 2 (Snapdragon 8 Gen 2) Docked mode has little GPU headroom at 30 fps.
- Game speed follows real time, not the frame rate, so the game does not slow down when the frame rate drops.
- Handheld mode is faster (about 25 fps outdoors against about 21.5 fps Docked) at a lower render resolution.
- The port stays at 30 fps by default. Unlocked, the game does not hold 60 fps: it drops many frames and the frame pacing is uneven. On the Odin 2
  (Handheld, Spring Village, camera turning) it settles near 40 fps (frame time p50 25 ms, p95 31 ms). The CPU's submit and
  present work, about 21 ms a frame, is the limit. For smooth play, keep the 30 fps default.
- `gpu_tick_rate 614.4` (`game.tsv`): the game's renderer reads GPU timestamps at 614.4 MHz. Without the row it reads its GPU
  time 32 times too short. With it, the same 60 fps test reached 40 fps sooner and used less GPU time a frame (p50 about 19 ms
  against 21-23 ms), at the same 680 MHz GPU clock. At the default 30 fps the row does not make the game lower its render
  resolution: with and without it, the main passes render at the full 1280x720 in Handheld and 1920x1080 in Docked, and the
  picture stays as sharp. Both builds hold 30 fps in Spring Village. Handheld measures the same with and without the row
  (GPU time p95 about 27-30 ms). In Docked the row gives slightly more headroom (GPU time p95 about 33 ms against 35 ms,
  frame time p95 about 37.7 ms against 39.5 ms), within the scene's variance.
- nx2android's `DM_GPU_TURBO=1` holds the GPU at its highest clock and uses more power. 3decker-NX has no such switch.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 | Adreno 740 | Turnip v26.0.0_R8 by K11MCH1 (`--vulkan-driver`) | 1.1.4 | `v0.5.0` | plays: the title, character creation, a new save, Spring Village, combat; 30 fps Handheld and Docked in Spring Village at the 30 fps setting |

### Quirks and known issues

- Docked mode is below the game's 30 fps target in most scenes (see Frame rate).
- A fresh install with no saved shaders rendered the title, character creation, the opening and the first house without
  glitches.
- The game's opening movie (`Mov001_F.bk2`) was not seen in testing.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
- There it draws with Turnip in system memory (`TU_DEBUG=sysmem`). If the picture has square blocks or flicker, that is the first thing to try in the driver settings.
