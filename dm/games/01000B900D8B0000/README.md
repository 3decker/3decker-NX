# Cadence of Hyrule: Crypt of the NecroDancer featuring The Legend of Zelda (`01000B900D8B0000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01000B900D8B0000) (db0c6fec, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the opening, up to the first dialogue, 60 fps.
>
> - Only the update 1.5.0 (`v458752`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.5.0 (`v458752`) over the base NSP, with Nintendo SDK 6.5.0, NVN and FMOD. The [profile](game.tsv) loads `main`, `subsdk0` (NintendoSDK_movie), `subsdk1` (GLSLC) and `sdk` through the shared rewriter and host.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 2 device models** (Adreno 740, Adreno 830), app 1.8.3 to 2.0.6. The longest run is of 10 minutes. #1434, #1436, #1789, #4809, #5375.
- **Problems: 1 report**: 1 that it closed or got stuck. All from device models where it also works.

## Profile and shaders

- The NPDM declares no system resource. The 3.14 GiB heap request fits in the profile's 3.25 GiB heap region.
- 3DECKER-NX: on Android the rewritten modules take 80 MB, so that request did not fit in the pool and the game closed at the start (report #1135). `mem_used` 84 MB makes the game ask for less. Not run on a phone yet.
- The shared shader splitter found 22 stages, 18 from `shaders_bin/` and four from `main`. All compiled for the Mac with Xcode 27.2 (27B52). The registered profile generated the same shader package and tables as the playtested profile.
- The four supplied add-ons were reported as owned and mounted during boot.

## Mac playtest

On an Apple M6 with macOS 27.2.1 (26B131), a fresh save reached the opening fairy dialogue after the story movie. The title, movie, tutorial scene and HUD rendered, and the game responded to controller input. The standing tutorial ran at about 60 fps with a median frame time of 16.7 ms. Resident memory settled near 1.9 GB. The log contained no runtime errors. Stereo output started with 19 underruns in the first 10 seconds and recorded none in the rest of the run.

Start a new game, choose an empty slot and select **Start Game**. To skip latency calibration in a smoke test, press B, then A on the adjustment screen. After the story movie, press Up to wake Cadence and reach the fairy dialogue.

## Open

- Rhythm calibration, later gameplay, co-op, DLC gameplay, the base NSP on its own and iOS remain untested. The final Mac app and iOS IPA were skipped.
