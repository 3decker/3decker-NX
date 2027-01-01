# Teenage Mutant Ninja Turtles: Shredder's Revenge (`0100FE701475A000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100FE701475A000) (db0c6fec, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)) by us. Players' reports are mixed: it works for two and closes at startup for three ([Open](#open)). The runs below are its author's, on a Mac.
>
> - Only the update 1.0.9 (`v589824`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - This is another release of the game, with its own ID. Online play is not available.

> **3DECKER-NX, 2026-12-28:** the crash of "EOS initialization" below is covered: this app already answers `EOS_*` calls offline when the pack holds the EOS module, and the option `DM_EOS_STANDIN` (on by default for this game only) does so also when it does not. Its answer differs from the author's: `EOS_Initialize` succeeds, offline, with a platform the game can use. Not run on a phone here yet.

Update 1.0.9 (v589824, title screen 1.0.0.342 - 8), SDK 13.3.2. Tribute Games' ParisEngine uses MonoGame on NVN, AudioRenderer for sound and NintendoSDK_movie for the opening MP4. The Mac route reaches local Story, Leonardo's character selection and Episode 1, Jaw-Breaking News! The game writes `GameSave.sav` as the new Story starts and loads it on a subsequent boot.

Standing still in Episode 1 on Apple M6 with macOS 27.2.1 and Xcode 27.2, frame time was 16.67 ms at p50 and 16.67–16.69 ms at p95. Memory settled near 3.0 GiB resident with 1.35 GiB of Metal allocations. AudioRenderer opened a real stereo output. The log recorded underruns during startup and none in the last 30 seconds.

The unsigned 828 MiB iPhone IPA built successfully and passed ZIP integrity verification.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 810), app 2.1.1. The longest run is of 8 minutes. #7060.
- **Problems: 3 reports**: 3 that it closed or got stuck. 2 device models sent only problems.

## What it needs

- The `main`, `subsdk0` (NintendoSDK_movie), `subsdk1` and `sdk` modules. The last two are byte-identical in this ExeFS and are loaded in the surveyed order. The profile leaves out `subsdk2` (GLSLC), whose compiler is unused.
- The NPDM declares zero system resource. The game requests a 3.14 GB heap in the profile's 3.25 GB heap region.
- The two supplied DLC packages carry licenses. The packer extracts both add-on indices and includes them with the game.

## Shaders

88 NVN shaders (35 pixel, 53 vertex), all compiled with the shared translation chain for Mac and iPhone. Six MGFX v10 effects in `main` yield 64 shaders. Thirteen raw-DEFLATE `.zxnb` effects in `Content/Shaders` yield the other 24. The Mac pipeline prebuild uses the 53 generated shader pairs. [MGFX effects in MonoGame XNB files](../../../peanuts-docs/reference/shaders.md#mgfx-effects-in-monogame-xnb-files)

3decker-NX reads the `.zxnb` effects since 2.0.0 (`dm/gfx/tools/ssr_zxnb.py`); before, a pack made in this app lacked those 24. Not run with the game yet.

## Mac route

Build the base NSP plus update with the NSP script's `--platform mac` and run its printed command. Set `DM_METAL_HUD=1` for the Metal HUD. From a fresh save, press A through the title, Story, New Game and difficulty, then hold Plus to skip How to Play. Press A through the character and palette selections and again when Leonardo shows OK. Hold Plus to skip the Story cutscene. Episode 1 starts at Channel 6 Studios.

## Found on this game

- **EOS initialization.** The generic unresolved-import stub reported success and the game dereferenced a null platform. The host now supplies `EOS_NotImplemented` as a fallback when no EOS NRO is loaded (and otherwise loads the NRO). [Online SDKs in NROs](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#online-sdks-in-nros)
- **EOS lobby calls in local character selection.** The game still called two lobby helpers after initialization failed. The calls at `main+0xa33e54` and `main+0xa33eac` pass through `main+0x75ae00` to query the lobby interface and dereference the null wrapper at `main+0x6d1b4c`. A function-matched patch omits those calls and leaves the local player state updates in the same routine. [Rewriter patch](https://github.com/seedds/nxnative/blob/main/dm/games/0100FE701475A000/patches.py)

## Open

- **It closes as the opening movie's screen loads (Android; reports #4523, #5846 and #8056, Adreno 740 and 650, three Turnip builds, apps 2.0.4, 2.0.8 and 2.1.4). Cause found in the code of 1.0.9 and in the three logs; the option against it has not run on a phone.** It is two threads and the host's vsync wait, not the graphics driver:
  - **What is null:** `main+0xfafa4` is MonoGame's SetRenderTargets reading the target it stored in the device's binding list (`+0x168`) a moment before. The thread that loads the movie's screen made that target and set it (`main+0x182660`), and the list is empty again when it reads it.
  - **Who empties it:** between storing and reading, `main+0xfaa70` begins a frame when none is begun (frame index `+0x18` below 0). That is so only inside Present (`main+0xfa970`), from the end of one frame until the next has its window texture. The host paces the game in that acquire, up to a whole period, so the loading thread often comes then. It starts a second acquire of its own and waits as well. Meanwhile the main thread begins its frame, draws and sets the screen as target, which clears the list.
  - **In the logs:** `[RED] BeginRecording re-entered` once in each, from the two begins. In the frame it closes the acquire waits add up to more than the frame lasted (59.0 of 34.2 ms, 55.8 of 32.7, 46.9 of 33.5), which takes two threads. No other long frame of the three logs does that.
  - **Why it works for some (#7060, #3866):** probably luck. It depends on when the loading thread comes, and those reports have no log.
  - **The option:** **Get past the opening movie** (`DM_NVN_ACQ_SHARE=1`, off). An acquire that comes while the thread that presents waits in one gets the same texture at once (`nvn_acqshare.h`), so the loading thread nearly always reads its own target before the main thread goes on. One that comes just as that wait ends can still lose the race. When the loading thread waits first nothing is shared: that order works as it is. `t_nvn_acqshare` runs the game's steps on two threads: null without it, the target with it. What the loading thread records there is dropped when the main thread begins the frame again, which is only the clearing of the new target.
  - **What shows it working:** the game gets to the movie, and the log on the phone has `acquire shared with the thread that waits for texture` (a report leaves that line out).
- The intro plays with the existing `DrawTexture with blending on` diagnostic. The tested movie frames are visible. [NVN DrawTexture](../../../peanuts-docs/reference/rendering.md#nvncommandbufferdrawtexture)
- Online play depends on the unavailable EOS SDK. Later episodes, local co-op, DLC modes, the base build, and iPhone gameplay are untested.
