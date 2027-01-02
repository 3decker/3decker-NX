<!-- PEANUTS: new profile (not in Banana Native), added 2026-12-18 -->

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/01009040091E0000) (255f1045, by GJR787878; GPL-3.0-only). **Most reports say it closes (1 that it works, 11 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: a phone with Turnip: the 3D scenes at 30 fps.
>
> - Only the update 1.2 (`v131072`) is accepted.
> - Keep it at 30 fps: faster, the game runs too fast.

# Wolfenstein II: The New Colossus (`01009040091E0000`)

Update 1.2 (v131072). id Tech 6 (GLSLC) on NVN, SDK 4.4.0; modules `main` and `sdk`. NPDM: 39-bit address space, 0 MB system resource. Shaders are IDCL v12 (Oodle Kraken) `.resources` archives: 4,366 shaders (583 compute, 543 geometry, 1,577 pixel, 1,663 vertex) split from `base/gameresources.resources`, `base/patch_1.resources` and `base/patch_2.resources`; 1,628 variation pairs. Provisional profile.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.0. The longest run is of 4 minutes. #6545.
- **Problems: 11 reports**: 8 that it closed or got stuck, 1 that it is slow, 2 that it could not be prepared. 5 device models sent only problems.

## Status

Played on a phone: boot, title, menus and the 3D campaign with player control. No crash, no `SetHeapSize` failure, no missing shader and no pipeline failure. The last run (v1.3.44, 785 s) averaged 29.8 fps (1% low 18.6, 20 stutters) at the game's own 30 fps, with sound on both outputs.

- **Frame rate — only 30 fps is normal speed.** The game sets NVN present interval 2 at startup (`present interval 1 → 2`) and steps its world 30 Hz per presented frame. Display pacing at 60 fps runs the game 2x and at 120 fps 4x (owner's phone runs, 2026-12-18). The profile keeps the game's own interval (`present_interval` left to its default `game`), with no `fps_limit`, `fps_modes` or `fps_limit_present` rows: 30 fps, normal speed, menus included, as on the Switch. Higher caps are not offered; true 60 fps needs the game's fixed 30 Hz frame step patched, a host cap only fast-forwards it.
- **Memory:** `mem_used 0x8000000` (128 MiB) is required: with the default 64 MB reported, `SetHeapSize` fails (`ResultLimitReached`), `nn::mem::StandardAllocator` stays null and the game crashes at its first `Sys_Alloc` (`sdk+0x89e78`, reading 0x1). With it the game boots and plays; footprint peaked at 2,261 MiB.
- **Shaders:** 4,366 shaders (583 compute, 543 geometry, 1,577 pixel, 1,663 vertex) and 1,628 variation pairs from the IDCL v12 archives `base/gameresources.resources`, `base/patch_1.resources` and `base/patch_2.resources` (`shader_files.tsv`). All render in play; no missing shader in the runs.
- **Sound:** two AudioOuts (`audio #0`, AudioRenderer, 2 channels; `audio #1`, default device, 6 channels); both play through 48 kHz stereo AAudio streams. The 785 s run had a few underruns (audio #0: 24, 20, 5 and 21 in four 2000-callback windows; audio #1: 3, 1). The 0637 run's lost sound was an audio-focus loss without a gain on ColorOS (fixed host-side separately, see Open).

## Tested on

| Device | Driver | Result |
|---|---|---|
| OPPO Pad 4 Pro (OPPO OPD2409), Snapdragon 8 Elite, Adreno 830v1, 15.1 GiB RAM, Android 17 (SDK 37) | Turnip_Gen8_V39-patched (`Mesa 27.0.0-devel (git-2648b2059f)`, Vulkan 1.4.367, driver ID 18) | Boots through title and menus into the 3D campaign; 30.0 fps steady (29.8 avg over 785 s, frame interval p50 33.3 ms), 30 fps in menus too. Earlier runs: 755 s, 264 s, 228 s, 317 s. No crash, no missing shader. |
| OPPO Pad 4 Pro (OPPO OPD2409), Adreno 830v1, Android 17 | Qualcomm system driver | not run |

## Builds

| Build | Display version | `main` | `sdk` |
|---|---|---|---|
| v131072 (package) | 1.2 | `f2fe5ef877839f4f9334388d278366b2` | `9de92bad67c4150268943ab4843ace65` |

## Files and shaders

- 4,366 shaders (1,663 vertex, 1,577 pixel, 543 geometry, 583 compute) in 3 RomFS files: `base/gameresources.resources`, `base/patch_1.resources` and `base/patch_2.resources` (`shader_files.tsv`); the IDCL v12 archives are Oodle Kraken compressed, with the id Tech 6 header layout.
- 1,628 vertex / pixel variation pairs (`shader_pairs.tsv`).
- Full split tables written by `dm/gfx/tools/shader_split.py`; targeted split not run yet.

## Open

- **Engine changes this profile relies on (not in this pull request):** the unsized storage-buffer write span (`nvn_buf_span` / `stage_writes` clamp, `engine/gfx/nvn/hle_nvn.c` and `engine/gfx/vk_android/vka_draw.c`): without it the 3D scenes fell to 22–27 fps with GPU idle, flicker and 219 MB a frame of texture re-uploads; with it `pace cost` recording is 3–4 ms and 30 fps holds. The id Tech 6 layout of `ssr_idcl.py` is needed to split this game's shaders. The audio-focus retry (`AudioFocus.java`, `GameActivity.java`) is needed on ColorOS when a focus loss gets no gain. They will be sent as separate pull requests.
- **Frame rate:** only the game's own 30 fps. 60/120 fps caps are not offered: they accelerate the game (2x / 4x). Speed at 30 fps is normal.
- **Memory:** `mem_reserve 0x100000000` and `mem_alias 0x10000000` are survey guesses (`# guess` in `game.tsv`); the heap check has not run. Footprint peaked at 2,261 MiB.
- **Shaders:** the targeted split of `shader_files.tsv` was not run; late-campaign shader variants were not all exercised.
- **Smoke route:** `smoke.tsv` is a phone-only boot route (fresh save, no input keys); the presses into the game were not recorded with `DM_KEYS`.
- **Sound:** underruns logged (tens of ms of zero padding in some windows); listening by ear (crackle) was not checked.
- **Qualcomm's system driver**, iPhone, iPad and Mac were not run.

## Reports: a stopped picture, and a crash in a worker (3decker-NX)

The first ones are of 2.0.2, on two phones: #3670 (Adreno 830) and #3714 and #3734 (one Adreno 642L phone, 8 GB, at 3 to 14 fps because of its GPU).

- **The picture stops and the sound goes on** in #3670 (after frame 3963, 141 s in, at a steady 30 fps; at least 16 s until the player left) and in #3714's first log (some 500 s in, as long). #3734's later log may be the same (its last seconds have no frame line), too short to tell. Turnip Gen8 V39 on the 830, Turnip 27.0.0-R2 on the 642L: two chips and two driver builds.
- **A third phone: #6797** (2.1.0, Adreno 750, 3decker-NX Turnip 2026.12.29), sent as a crash. Its log has none: after frame 17476, some 10 minutes in at a steady 30 fps, no frame line comes again while the sound plays on. In the 9.1 s after the player came back to it the replay thread is not among the six busiest, and `0x1002`, `0x1005` and `0x1004` each work a tenth of the time. So the game's threads wake and wait again, and no frame is handed over.
- **It is not the GPU:** a fence that makes no progress for 6 s is reported as `GPU hang`, and none of these logs has that line. No error, no failed file and no shader line comes near the stop either. The game's own sound output plays on at an even level.
- **What the game waits for is not known.** These logs have no line on the threads. The main thread (`0x1001`) waits all the run for `0x1002`, the game's real first thread, and the game never yields, so the `no new picture` lines of 2.0.3 and later do not come here. The `stopped picture` lines (on the phone only) name `0x1002` and the busiest worker. `DM_STALL_DUMP=10` in Extra environment puts the whole thread list in the log (the stack of a thread that is in no wait, `stopped picture: ... guest stack`, stays on the phone).
- **The crash is something else:** #3734's first log, 326 s in, on WN-Turnip-1.19-p. Worker `0x1005` reads `0x100000907` at `main+0x1a07908` (from `main+0x17d5e7c`, `main+0x4a416c`, `main+0x127eaf4`). The object in `x21` points to a block whose words look like a freed one of the heap (size `0x6101`, both links to itself). So a worker probably used memory that was given back; by whom is open.

## The GPU hang at the first scene on the Adreno 725 (3decker-NX, cause not proven)

Reports #4520, #5430 and #5754 (apps 2.0.4 to 2.0.8): the device is lost as the first mission starts, at frames 1587, 1546 and 1563. All three GPUs are an Adreno 725 (#4520 says 730 in its title; its log says 725), with three Turnip builds. [Youngblood](../01003BD00CAAE000/README.md)'s #8051 is the same GPU and the same kind of frame.

- **What the logs say:** the submission that does not end is the same one each time: the first of the first frame with the 3D scene, 229 draws. In that frame the game samples its pass's own depth while writing it for the first time, and counts occlusion for the first time. No log names the pass or the draw.
- **Where it does not happen:** players with an Adreno 740 (#6545) and an SM8650 phone (#7614) play with Turnip T31v2, the build of #5754. #6797 (Adreno 750) and #3670 (Adreno 830) get far past that frame. #4563 (Adreno 730, Qualcomm's driver) reached frame 27755 and hung there, so it is another case.
- **Likely, not proven:** the driver. Mesa has fixes of its own for this GPU family (merge requests 47178 and 45752: wrong registers, descriptor prefetch, a fence these chips do not have). The app's own test driver, **3decker-NX Turnip** 2026.12.29, has both; whether each of the players' builds has them is not known.
- **What to ask for:** one run with **3decker-NX Turnip (test)**. If it still hangs, a run with `DM_VK_BREADCRUMB=2` (the log on the phone then names the last pass; from 2.1.8 a report carries the kind of step, the pipeline's hash and the shader keys as `GPU stop:` lines, and before it none, so the player has to share the log file; `DM_VK_CRUMBS` is the Switch 2 engine's name and does nothing here), and one with `DM_VK_NO_FB_LOOP=1`.
