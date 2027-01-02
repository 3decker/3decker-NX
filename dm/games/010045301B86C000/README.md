# Romancing SaGa 2: Revenge of the Seven (`010045301B86C000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, f7e41dd; by rospec14, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 1.8.4. The longest run is of 7 minutes. #2109.
- It runs, with 1 to 3 stars: 1 report.
- No report of a problem.

## Status

- Unreal Engine 4, Nintendo SDK 16, NVN.
- Builds: 1.1.0 (`v196608`). The preparation takes these versions only.
- Reported there as **experimental**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `fps_ceiling 30`: no such key here; the game's own pacing decides, and Settings can cap the rate at 30.
- `gpu_tick_rate`: GPU timestamps count at 614.4 MHz here for every game.

## Patches

- texture streamer: a mip kept without adding size does not end the loop: Unreal's KeepOneMip answers 0 for a mip that adds no storage (sparse textures take whole 64 KB tiles), the loop takes that as nothing left to keep, and the big mips are read again half a second later: blurred field and characters after every menu.

## From the source profile (another app)

### Game version

- Update 1.1.0 (v196608, main build `d7a32c718e9d63639fa1cc7ef29b836d`) on the USA base game. The texture streaming patch (`patches.py`) applies to this main build only; another update ports without it.

### Frame rate

- 30 fps, as on the Switch. Game speed follows real time, so it runs at normal speed at 30 and 60 fps. A frame takes 24 to 35 ms of work in the story and the field on the AYN Odin 2, so the profile caps at 30 (`fps_ceiling 30`); `--fps60` lifts the cap, but the game does not hold 60.
- Towns are the heaviest scenes. In Avalon, without the profile's `DM_VK_X_FENCES=1`, each Vulkan submit waited about 20 ms on a lock in Turnip's emulated timeline semaphore, and frames took 41.5 ms (24 fps). With fences, frames take 33.2 ms p50 and 37 ms p95, so the game holds 30 fps.
- Power, whole device, handheld mode (the default, `docked=0` in the pause menu, 1280x720):
  - In the Sealed Cave: about 4.7 W, about 6.5 hours on the Odin 2's battery.
  - In Avalon: about 6.6 W, about 4.7 hours.
  - Power follows the frame rate. Each frame costs about 220 mJ in Avalon, whatever the settings below, so the cost is the game's work per frame.
- Docked mode renders at 1600x900. It draws about 5.6 W in the Sealed Cave and about 8 W in Avalon.
- These were measured in Avalon and are left out, as they did not help:
  - `DM_NVN_ASYNC=1` and `DM_VK_MT_REPLAY=1` used about half a core more and made frame p95 worse (about 47 ms).
  - `DM_PIN_REPLAY=prime`, `DM_NO_ADPF=1` and `DM_SVC_SPIN=1` changed nothing.
  - The Turnip build MrPurpleTurnip was slower (about 41 ms frames).
- On this device's kernel, the GPU busy and clock files under `/sys/class/kgsl` do not update while the game runs. Performance overlays that read them show a fixed value (for example 39% at 680 MHz).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 (Android 13) | Adreno 740 | Mesa Turnip KIMCHI v26.0.0_R8 (`--vulkan-driver`) | 1.1.0 (v196608) | `v0.5.0` | plays: the intro, a new game with naming, the opening story, the field, the Sealed Cave and its battles, the start menu, saving and Continue; a fresh install with no shader caches |

### Quirks and known issues

- The name is typed in Android's keyboard; the game takes it about a second after the keyboard closes.
- Unreal's texture streamer dropped the big mip levels of every texture that was not drawn for a frame, so the field and the characters were blurry for about half a second after each start menu toggle and battle or dungeon camera cut. `patches.py` fixes the game's keep loop (KeepOneMip, see the comment there); on another main build the blur comes back.
- After a fresh install, the Vulkan pipelines are built in the background the first time each scene is seen, and a draw that needs one is left out of the frame until it is ready. On the Odin 2 the first 12 minutes (intro, title, Continue, the Sealed Cave field, battles) built 773 pipelines and left out 1,785 of about 12 million draws, with no stalls from pipeline builds and nothing visibly wrong. The caches (`vk_pipelines.bin`, `vk_pipeline_cache.bin`) then keep them for later runs.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
- The text of the name entry must reach the game about 1 s after the keyboard closes (`DM_SWKBD_SETTLE_MS` there). There is no such wait here: if the name confirmation closes by itself, that is why.
