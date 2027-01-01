# Plants vs. Zombies: Replanted (`01008C50239BE000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01008C50239BE000) (0dfd81e4, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on a Mac. [iTriedGit's kit](https://github.com/davdxpx/peanuts-kits/pull/658) played the same version at 60 fps on an AYN Thor (Adreno 740, Turnip): menus, saves and about 15 minutes of levels up to 5-10.
>
> - Only the update 1.5.1 (`v393216`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.5.1 (`v393216`) over the base NSP uses Unity 6000.0.52f1 IL2CPP, FMOD and NVN 55.15 from Nintendo SDK 20.5.17. The [profile](game.tsv) loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 7 reports of 4 or 5 stars from 5 device models** (Adreno 740, Xclipse 550, Adreno 650, Adreno 810, Mali-G615 MC2), app 1.8.2 to 2.1.0. The longest run is of 18 minutes. #1148, #1359, #1489, #3053, #3521, #4829, #7287.
- No report of a problem.

## Build and boot

The Mac development build compiled all 2,008 shader stages. It found 1,997 in Unity assets under `Data` and 11 GLSLC stages in `main`. The game selects near-zero NVN depth, which the profile uses for pipeline prebuilds.

The first 15 seconds of `nnMain` used address regions within the first 3.21 GiB of the 4.375 GiB alias region. A second Mac boot with `DM_ALIAS_SIZE=0x118000000` also reached the title screen. The existing SDK-wide rewrite matches the [address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area). The optional Unity `ALLOC_BUCKET` matcher skipped its cut because this build passes the allocator name in `x0` and the following arguments as pointers. The observed startup allocation fits with the game's allocator intact.

## Mac testing

On 2026-12-05, the development host reached the title screen and opened EA's first-run agreement from a fresh save on an Apple M6 Mac mini with macOS 27.2.1 and Xcode 27.2 (27B52). At 1920×1080 with the Metal HUD enabled and default game pacing, the title screen submitted 596 presents in 10 seconds (**59.6 FPS**) on first launch and 600 presents in 10 seconds (**60.0 FPS**) on the cached launch. Neither run recorded a missing shader or crashed. Audio underruns occurred during first-start loading, stopped by the title screen and did not recur on the cached launch.

After the player accepted EA's User Agreement, a brief Adventure test reached the opening lawn tutorial and placed a Peashooter. The Mac displayed 600 frames in each 10-second sample (**60.0 FPS**) before and after planting, at 1920×1080 with the Metal HUD enabled and the 4.375 GiB alias region. The run completed these scenes without missing shaders, crashes, audio underruns or `[RED]` lines.

Later levels, the standalone base version and iOS remain unverified. Final Mac and iOS builds were skipped.

## Running on the Mac

Use `--platform mac` with the [NSP build script](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) and run the command it prints. Press **A** at the title screen to open first-run setup, then choose **Adventure** from the main menu.
