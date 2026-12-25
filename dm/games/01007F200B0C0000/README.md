# Ys VIII: Lacrimosa of DANA (`01007F200B0C0000`)

> **3decker-NX:** profile from upstream PR igawa6/peanuts-native#3399, not yet tested in 3decker-NX (sin probar). The runs below are the PR author's, on Peanuts Native.

<!-- games table row: sdk=4.5.0 | engine=Nihon Falcom -->

Update 1.0.5 (`v327680`) over the base game, SDK 4.5.0 (`nnSdk-4_5_0-Release`). Nihon Falcom engine (NIS America Switch port with `NintendoSDK_movie`) on NVN. Modules `main`, `subsdk0`, and `sdk`.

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

- **The game closes while it loads (3decker-NX reports 895, 901 and 1024; 1.0.5, app 1.8.0; not fixed).** After 772, 722 and 1,460 s, on an Adreno 740 and an Adreno 650 with two Turnip versions, with and without add-ons and frame generation: the same read at `main+0x3ecb68` (x0 = -1).
  - **Read in the three dumps:** the thread is one of the three workers of a job pool (0x1002 to 0x1004, one per core). It had waited 30.5, 28.3 and 6.3 s on the pool's auto-clear event (`main+0x76ca78`, condition key `+0x76ca98`), was woken, took the list's lock (`main+0x72aac8`) and read the first job of a list whose head (`main+0x76d3d0`) points at itself with a count of 0: the list was empty. The main thread had signalled that event twice, 10 to 27 ms before, and the two other workers had taken a job each. The dead worker's wait was ended by another worker, not by the main thread. A loading thread had just been made. Nothing had grown: 25 handles of 4,096, 45 to 48 threads made in all, so the time is only how long it takes to meet such a load.
  - **Inferred, not read in the code:** a worker that takes a job and sees another left signals the event again; when the main thread's second signal has already woken a worker for that job, a third one wakes to an empty list. A model of the pool with the host's SVC rules gives the dumps' waits only with such a signal, and never when the worker looks at the list again. On the Switch a woken worker probably takes the first job before the second is posted; here a wake-up is slower.
  - **To settle it:** `DM_CRASH_CODE=1` in Extra environment puts the instructions around the crash and its callers in the report; the fix would be a `patches.tsv` cut that sends a worker that finds the list empty back to its wait. `DM_CV_HANDOFF=0x76ca98` (an experiment, not tried on a phone) makes the signaller stand until the woken worker blocks: a run that goes well past the usual time with it speaks for the cause, one that still closes there with the lines `DM_CV_HANDOFF: ... stood` says that both jobs are posted under one lock, or that the cause is another.
- Base `1.0.0` (`v0`) build IDs and iOS / macOS runtime validation.
