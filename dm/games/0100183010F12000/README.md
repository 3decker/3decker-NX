<!-- PEANUTS: Android bring-up of JUMP FORCE - Deluxe Edition -->

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #890](https://github.com/igawa6/peanuts-native/pull/890) (e3e6310a, by 0ore; GPL-3.0-or-later). **Most reports are of problems (24 that it works, 77 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: Lenovo TB323FU (Adreno 840), Turnip Gen8 V39 and Qualcomm's driver: menus, Create Avatar and fights on the New York stage, 30 and 60 fps.
>
> - Only the update 1.08 (`v458752`) is accepted.
> - It has no online play. Only the New York stage has been played.

# JUMP FORCE - Deluxe Edition (`0100183010F12000`)

Base game v0 (10.5 GB) and update v458752 (1.08, 1.8 GB): 459 RomFS files, 10.5 GB, most of it in two Unreal paks (`J5/Content/Paks/pakchunk0-Switch.pak`, 151,223 files, and `pakchunk1-Switch.pak`, 70,666), 186 MP4 movies and 43 CRIWARE `.awb` sound banks. SDK 9.3.1. Unreal Engine 4 (4.22, from its pak version) on NVN. Modules `main` (build `1667568420912c733119f8ed92a52794`), `subsdk0` (NintendoSDK_movie, `5a7ada8dd7447c10aa244944f64d0aff`) and `sdk` (`ad3fdfbd62a5f4b082d385ffe420d440`): the same `sdk` and `subsdk0` builds as [DRAGON BALL Z: KAKAROT](../010051C0134F8000/README.md).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 24 reports of 4 or 5 stars from 20 device models** (Adreno 750, Adreno 830, Adreno 740, Adreno 735, Adreno 825, Xclipse 940 and others), app 1.8.3 to 2.1.4. The longest run is of 43 minutes. The last 8: #6313, #6333, #6979, #7220, #7514, #7528, #7805, #8020.
- It runs, with 1 to 3 stars: 11 reports.
- **Problems: 77 reports**: 19 that it closed or got stuck, 16 of wrong graphics, 42 that it is slow. 28 device models sent only problems.

## Status

Bring-up on Android: boots to the menus, Create Avatar and fights on the New York stage at 60 fps (fights stepped for 60: Frame rate) (Adreno 840, Turnip and the system driver). Two `patches.py` cuts let the online client setup go on without the network (no online play).

## Files and shaders

- **Resolved: the PC split found no shader.** The paks are version 8 of Unreal Engine 4.22: the footer holds four compression method names (its magic 0xac bytes from the end, not 0xcc) and an entry's compression method index is one byte, so an entry is 50 bytes, not 53 (`dm/gfx/tools/uepak.py`). Unencrypted, Zlib. With that the split reads them: 16,963 shaders (12,561 pixel, 3,948 vertex, 451 compute, 3 geometry), the global cache's (`Engine/GlobalShaderCache-GLSL_SWITCH.bin`, each program a zlib stream of a GLSLC output) and the cooked packages'.

## Memory

- Provisional, the survey's: Unreal's 62 GB reservation as Kakarot's, the NPDM's 40 MB of system resource. `ue_malloc.py` does not cut this main's FMallocBinned3 (its name getter is vtable slot 17, a layout the host does not know), so the game's own allocator runs in the 64 GB alias region.

## Frame rate

- **Resolved: 60 fps fights ran twice as fast.** The J5 engine's Tick (`main+0xb4e00`) steps the battle (Bandai's CS framework, `CS::CSTickInfo` with a float step at +4) in fixed 1/60 s steps, as many a frame as the byte at engine+0x3d1 says: 2 in the shipped mode (the game's own 30/60 switch at `main+0x78150` writes 2 with a 30 limit, 1 with 60). Menus run on Unreal's delta time and were right. The profile's `fpslocker_plan` replaces the mode test (`main+0xb4f24`..`0xb4f38`) by a load of 60 / fps (`vsync_u32` row on the plan's data page) into the step count, and a `target_f32` row writes `t.MaxFPS` (the host's own write is off with rows). The rows follow the limiter, so `fps_limit 30` is the default and 60 a choice. Tablet: 59.7 fps, fights at normal speed and smooth; 30 keeps two steps a frame. 20 and 15 would take three and four steps; 45 and 40 are not offered by these rows (whole vsyncs only). 120 does not work: one 1/120 s step a frame (the data page held 120 / fps and 1 / fps, checked with `peek`) still ran fights twice as fast, since their move frames advance once a step whatever its length.

### Below the cap (3decker-NX, not tried on a phone)

The step count row is `vsync_owed_u32` with at most 3 steps: a phone that does not hold the cap gives a late frame the steps it owes, so fights keep their speed down to 20 fps instead of slowing with the frame rate ([how](../../../peanuts-docs/reference/frame-rate.md#a-game-with-a-fixed-step-runs-slow-when-the-phone-does-not-hold-the-cap-android)). While the cap is held the row writes what it wrote before.

- **This row is the step, not a limiter:** the plan's `ldr w10, [x9]` replaces the test of the engine's mode byte (`ldrb w8, [x22, #0x3d1]` … `cinc w10, w10, eq`), whose result is the number of 1/60 s battle steps the Tick runs. At the same 60 fps two steps ran fights twice as fast and one at normal speed (above). The limiter is the other row, `t.MaxFPS`, which stays at the cap.
- **Three steps:** each is the game's own 1/60 s step, run one after the other as its 30 fps mode runs two, so a hit is still checked every 1/60 s. The 20 fps cap already ran three.
- **Under 20 fps** (half of the slow reports) fights still slow down: at 16 fps and the 30 cap 80 % speed, where it was 53 %.
- **To check on a phone:** the fight's timer against a stopwatch at 60 on a phone that gives 30 to 50; that a button press is not taken twice in a frame of three steps.

## Rendering

- **Resolved: black floors, streets and props, black blotches on characters.** Its streamed ASTC textures carry the SPARSE flag in ordinary CPU-uncached pools and get mip levels from the CPU after their first use; they were filled once and the later levels stayed zero blocks, which Adreno decodes as NaN ([SPARSE-flagged textures in ordinary pools](https://github.com/igawa6/peanuts-native/blob/e3e6310a/docs/reference/nvn-objects.md#sparse-flagged-textures-in-ordinary-pools-vulkan-replay)). Profile keys `tex_flush_upload` and `tex_dirty_upload` cover the textures still empty at first use.

## Open

- Movies (MP4 through NintendoSDK_movie), CRIWARE sound and longer play not checked yet; frame rate beyond the first stage not measured.
- **Black screen in some phones (3decker-NX), cause not known.** Reports #3464, #3469 (Adreno 735) and #3923 (Mali-G57). It is not a wait: the game draws at 24 to 30 fps until the player stops it, and #3464 says that the opening does not appear while its music plays. Both Adreno logs run a pack made by app 1.8.3. A new log settles whether the movie is the black part: `[asked]` counts `movie picture` and `movie packet with no picture`, with the time of the last one. Pictures made and nothing seen is drawing; packets without a picture is the decoder.
- **Black screen, what the later logs say (3decker-NX, 2027-01-01).** #3464, #3469 and #3477 are one phone (Adreno 735) with a pack made by app 1.8.3. In all three the replay leaves out about half the draws (1,265 of 2,245, 489 of 995 and 1,153 of 2,135 a frame) with no pipeline failed or waiting; in some 75 other logs of the game next to none is left out. Probable cause: that pack lacks shaders. Not proven: the lines that name them are not in the part of the log that was sent. To try: prepare the game again with a current version. #3923 (Mali-G57) does not fit this and stays unknown.
- **Stops while loading (3decker-NX):** #6550 and #7046 (Mali-G610, app 2.1.0 and 2.1.2) stop themselves at the same place (`main+0x85d8e0`), and both could not unpack the same prepared shader (`80a7289ace814b35`): a file of the prepared game damaged on the phone. The app now says so, and Prepare again makes that part again ([Skipped work warning](../../../peanuts-docs/reference/rendering.md#skipped-work-warning)).
- **Slow (3decker-NX):** in #3439, #3590 and #3628 (Mali-G615, 7 to 16 fps) the GPU is busy 38 to 59 ms a frame at the median and up to 119 ms, at resolution 1x. Also no wait; a lower resolution (0.75x or 0.5x) is what a player can try.

## Found on this game

- The Unreal Engine 4.22 version 8 pak layout (above, Files and shaders).
- [SPARSE-flagged textures in ordinary pools](https://github.com/igawa6/peanuts-native/blob/e3e6310a/docs/reference/nvn-objects.md#sparse-flagged-textures-in-ordinary-pools-vulkan-replay) (above, Rendering).

## Opened on the Switch 2 side (3decker-NX)

Reports #3317 (1.9.1, Adreno 825), #3976 and #3977 (2.0.3, Adreno 840, one session): the game closes before its first picture, reading address 0 at `main+0x278eab0`. That is the online client that was never made (above): `patches.tsv`'s two cuts belong to this profile, and the Switch 2 side, which has no profile for this game, does not apply them while its SSL service refuses the certificate imports too. The game has to be added on the Switch 1 side; the app offers that when a Switch 1 game is picked on the other one.

## Black screen: several faults, not one (3decker-NX, 2027-01-01)

Six of the game's 116 reports say black screen. They come from four phones, and their logs do not share one cause.

- **#4982 (Mali-G720 MC7, PanVK 27.0.0-devel, app 2.0.4): proven.** The driver refuses the screen's images in every format and usage tried (`vkCreateSwapchainKHR` -1000072003), so the game runs and nothing is shown. The same phone model plays with the system driver (#2271). The app says so on screen once a run and names the setting (`GameActivity.screenRefusedNotice`); there is nothing to fix in the game's profile.
- **#3464, #3469, #3477 (one phone, Adreno 735): probably its prepared game.** About half the draws are left out. It is neither the age of the pack nor the GPU model alone: #2271, #3178 (also Adreno 735), #3439 and #6517 run packs made by the same app 1.8.3 and leave out 0 to 0.1 a frame. Nor is it the GPU and driver alone: #4260 and #6313 play on an Adreno 735 with the same Turnip v26.0.0 R8 as #3464 (their logs were not sent, so their draws left out are not known). Preparing the game again is what would settle it.
- **#5533 (Adreno 710, Mesa Turnip v27.0.0-20261117-r3, app 2.0.6): the driver is suspected, not proven.** No draw is left out and 104 movie pictures were made. The same phone model with the same pack and settings plays with another Turnip build (#5506, T31v2). One run with that build again, from the same place, settles it.
- **#3923 (Mali-G57, app 2.0.3): not known.** 2.7 of 512 draws a frame left out, the phone hot, 0.5x resolution.
