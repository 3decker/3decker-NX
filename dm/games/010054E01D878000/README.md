# EA SPORTS FC 25 (`010054E01D878000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010054E01D878000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: an offline Kick Off match to 15:04 on the match clock.
>
> - Only the update 1.7e.e73a (`v1703936`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.7e.e73a (`v1703936`) uses Frostbite and Nintendo SDK 17.5.0. The game loads its NVN renderer from `Engine.Render.Core2.PlatformNvn.nro`, which the NSP script collects from the RomFS.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 650, Mali-G615 MC6), app 1.8.6 to 2.1.0. The longest run is of 18 minutes. #6349, #6501.
- It runs, with 1 to 3 stars: 4 reports.
- **Problems: 11 reports**: 3 that it closed or got stuck, 7 of wrong graphics, 1 that it could not be prepared. 5 device models sent only problems.

## Hands, arms and legs missing (3decker-NX, open)

Reports #3356, #3998, #4318, #5947, #7399 and #7411, and ten more of EA SPORTS FC 26 (#2661, #2667, #2837, #4315, #4860 and others), which name cutscenes, replays and celebrations. They ran on several Turnips, RADV, PanVK and Qualcomm's own driver, so it is not one driver. The logs of this game have no missing shader, no failed pipeline and no occlusion query. `asynchronous: 255 queued, 206 made` is not 49 lost pipelines: the jobs the frame takes back are built there and not counted as made.

The cause is not known. What is missing is whether those draws reach the GPU: the log now says `render conditions per frame: … draws left out` when a condition of the game drops them. It stays in the phone's own log; reports do not carry it (`Feedback.java`, kind `parts`). A whole log of a replay without that line rules it out.

## Memory

The NPDM declares 6 MiB of system resource. The game asks for a 1.22 GiB heap, which fits in a 1.25 GiB heap region. The shared SDK rules shrink the address-region node area and align large regions to 2 MiB in the compact layout. The short Mac match test ran with a 4.25 GiB alias region. Near 15 minutes on the match clock, 622 live regions reached within 64 KiB of the top, with about 1.37 GiB in gaps and a largest gap of 126 MiB. Longer sessions and the compact layout on iOS remain unverified. [The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)

## Graphics

The shared Frostbite reader extracts `CompiledBytecode` resources from the `Data` and `Patch` superbundles with the game's Oodle decoder. Ten of 49 captured startup shaders had identical code to extracted records and differed only in control bytes `0x7d0` through `0x7e7`. The renderer shares control sections across these GLSLC compile metadata variants. The profile excludes that range from shader keys, resolving all 49 captures and reducing the map from 10,333 to 8,547 keys. All 8,547 Mac shader libraries built. The game sets the NVN near plane to zero, which the profile also selects for prebuild. [Frostbite superbundles](../../../peanuts-docs/reference/shaders.md#compiledbytecode-resources-in-frostbite-superbundles) · [Shared control sections](../../../peanuts-docs/reference/shaders.md#control-sections-shared-among-shaders-that-differ-only-in-their-compile-information)

## Frame rate

<!-- 3DECKER-NX --> **In this app it starts at 30, as on the console; 60 is a choice of the player.** nxnative's profile targets 60 fps. The shared Frostbite locator finds the simulation settings through the game's inlined registry lookup and matches its frame-regulator setter. Both code forms appear in base 1.0.0 and update 1.7e.e73a. The update was also checked at runtime. Set `DM_FPS_TARGET=0` for stock pacing. [Frostbite's simulation rate](../../../peanuts-docs/reference/frame-rate.md#frostbites-simulation-rate-found-by-name) <!-- 3DECKER-NX --> **Here:** until 2.1.8 this app's locator did not know this form, so the game kept its own 30 fps with 60 chosen, at the right speed. It now has nxnative's code for it; not run on a phone. To check: an offline match must show about 60 fps, and with six-minute halves the match clock must go 1:15 in ten seconds, as at 30.

On 2026-12-09, the update submitted 59.8 fps with the 60 fps target and 29.9 fps with stock pacing in offline Kick Off, Atlanta United vs. Orlando City at Mercedes-Benz Stadium. The same development host ran both settings on an Apple M6 Mac mini (macOS 27.2.1, Xcode 27.2, 1920 × 1080 game image, 1280 × 720 drawable, compact alias layout). Four intervals between screenshot captures contributed about 17 seconds of submit timings per run. In a 10-second stretch of play, the match clock advanced 1:15 at each setting, the expected rate for six-minute halves. Metal reported no display timestamps.

The normal Mac address layout booted at the profile's 60 fps default and reached 600 frames. An earlier headless boot with that layout hit a `SIGBUS` in guest initialization before the timing code ran. Its cause is open.

## Mac testing

On 2026-12-09, the development build passed first-run setup and reached 15:04 in offline Kick Off, Atlanta United vs. Orlando City at Mercedes-Benz Stadium. Two 15-second samples on an Apple M6 Mac mini (macOS 27.2.1, Xcode 27.2, 1920 × 1080 game image, 1280 × 720 drawable) both submitted 29.9 FPS. Median frame intervals were 33.30 and 33.34 ms. Metal did not provide display timestamps for those samples.

The initial match used native 30 FPS pacing. That run and the frame-rate comparison completed without missing shaders or crashes. The logs record intermittent audio underruns at startup. Final Mac and iOS packages, online play, and a full match were outside these checks.

A separate boot with the default Mac address layout reached 300 frames with the refreshed prewarm list. The 572 rows captured from this update prepared in 4.44 seconds with the pipeline archive off. The host skipped shader keys from the older captures that are absent from this update's map.
