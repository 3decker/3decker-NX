# Ys VIII: Lacrimosa of DANA (`01007F200B0C0000`)

> **3decker-NX:** profile from upstream PR igawa6/peanuts-native#3399. **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are the PR author's, on Peanuts Native.

<!-- games table row: sdk=4.5.0 | engine=Nihon Falcom -->

Update 1.0.5 (`v327680`) over the base game, SDK 4.5.0 (`nnSdk-4_5_0-Release`). Nihon Falcom engine (NIS America Switch port with `NintendoSDK_movie`) on NVN. Modules `main`, `subsdk0`, and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 10 reports of 4 or 5 stars from 4 device models** (Adreno 740, Adreno 725, Adreno 825, Adreno 830), app 1.8.0 to 2.1.4. The longest run is of 66 minutes. The last 8: #902, #1179, #4620, #6053, #6127, #6186, #7712, #7911.
- **Problems: 5 reports**: 4 that it closed or got stuck, 1 that it is slow. 1 device model sent only problems.

## Status

- Plays on Android through the opening movie (`1920x1080` AVC), title screen, menus, 3D field exploration, combat, all 12 DLC add-ons (`01007F200B0C1013` to `01007F200B0C1021`), controller input, and transactional saves (`savedata/nxsave`).
- Frame rate (Game owned): **30 fps** (`29.8 fps` on `59.53 Hz` panel, `present_interval 2`, `33.6 ms` p50 frame time) at 1080p; reaches ~`59.5 fps` presented with LSFG x2 frame generation.
- Audio runs cleanly at 48 kHz with 0 underruns across 192,000+ callbacks (`0.30 ms` mean render time).
- Memory peak: `1807 MiB` resident footprint (`864 MiB` placed pools, `236 MiB` images, `64 MiB` scratch under `3.25 GB` heap limit).
- All 156 Vulkan shaders (`88` vertex, `68` pixel; `176` variation pairs) extracted from `data.dat` (`FAFULLFS`) compile cleanly with 0 failed pipelines (`138` graphics pipelines built in-session; `176` shader part programs prepared in `1.0 s` cold start).

## Tested on

- **Retroid Pocket 6** (Snapdragon 8 Gen 2, Adreno 740, 12 GB RAM, Android 13 / SDK 33, Docked 1080p, `sgsr1`):
  - **Turnip-8Gen3-Peanuts-2648b2059f** (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`, `peanuts-native-0.2.2.1-dev`, commit `08226e2c590e`): 12.6-minute session (`22,694+` frames) covering intro movie, new game, field exploration, combat, and 45 atomic save commits with 0 crashes and 0 graphical issues.
  - **Qualcomm Adreno 740 system driver** (`Vulkan 1.3`, `peanuts-native-0.2.2.1-dev`, commit `08226e2c590e`): verified direct boot into gameplay with clean rendering and locked 30 fps pacing.
  - **Turnip + 12 DLCs** (`1.46 MB` across `01007F200B0C1013` to `01007F200B0C1021`): verified `DM_AOC_DIR` mounting (`12 add-on contents`) and claiming all 12 DLC sets in-game.

## Builds

- `v327680` (`1.0.5`): `main=f7c4835fd8ae9d1001e3910bbc981dce`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8` (156 shaders in `data.dat`).

## Open

- **The game closed while it loaded (3decker-NX reports 895, 901 and 1024; 1.0.5, app 1.8.0): patched, not tried in 3decker-NX (sin probar).** All three stop at `main+0x3ecb68` (x0 = -1), after 772, 722 and 1,460 s, on two GPUs and two Turnip versions: a worker of the game's job pool takes a job from an empty list.
  - **Cause:** the workers wait for one auto-clear event, take the first job, signal the event again when jobs are left, and never check that there is one. When the second job is queued before the first worker has the lock, that extra signal wakes a worker for a job another one has already taken. The window is a thread's wake-up time, longer here than on the Switch; it can only be met when the game posts jobs, at a load, so there is no fixed time. The dumps show it: the dead worker's wait was ended by another worker, and the list head points at itself with a count of 0.
  - **Fix:** `patches.tsv`, three cuts by nx2android (2c020112), who read the game's code, met the same crash at the same address on New Game (1 of their first 3) and then played about an hour on an AYN Odin 3: a worker that finds the list empty gives the lock back and waits again.
- Base `1.0.0` (`v0`) build IDs and iOS / macOS runtime validation.
