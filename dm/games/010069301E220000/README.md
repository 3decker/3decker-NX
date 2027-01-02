# MARVEL vs. CAPCOM Fighting Collection: Arcade Classics (`010069301E220000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010069301E220000) (71efc191, by seedds; MIT). **Players' reports are mixed (5 that it works, 3 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: a training match of Marvel vs. Capcom 2, 60 fps; the other six games were not tried.
>
> - Only the update 1.0.4 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.0.4 (`v262144`) over the base NSP. The game uses Capcom's MT Framework on NVN with Nintendo SDK 16.2.4. The shared host and rewriter load `main` and `sdk`. [Game profile](game.tsv)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 4 device models** (Adreno 660, Adreno 650, Adreno 722, Adreno 830), app 2.0.3 to 2.1.3. The longest run is of 29 minutes. #3876, #4424, #5398, #5896, #7603.
- **Problems: 3 reports**: 3 that it closed or got stuck. 2 device models sent only problems.

## Profile and shaders

- The NPDM declares zero system resource. The game requested a 3.14 GiB heap within the 3.25 GiB heap region.
- The game sets NVN's near depth to zero. The profile uses `depth_mode zero` to match when building offline pipelines.
- RomFS has 619 MT Framework ARC archives. The single headed SPK in `nativeNXx64/sa/NX_64/root.arc` supplies 108 vertex and 108 pixel shaders. The shared reader split all 216, and all compiled for macOS with Xcode 27.2 (27B52). [MT Framework shader packages](../../../peanuts-docs/reference/shaders.md#spk-shader-package-in-an-mt-framework-arc)

## Mac playtest

On a MacBook Pro (Mac16,7) with Apple M4 Pro and macOS 27.2.1 (26B131), the game reached the title screen, created a save, navigated the menus, and rendered a live **Marvel vs. Capcom 2: New Age of Heroes** training match (Ruby Heart / SonSon / Amingo vs. Cable / Marrow / Cyclops) with responsive controls. Over the final 601 frames of the standing match, it averaged 60.0 fps with a 16.67 ms median and 16.84 ms p95 frame time (59.9 fps over the final 3,600 frames, 16.67 ms median, 16.82 ms p95). Resident memory held steady at 1474 MiB during the match (~907 MiB in the collection menu). The host produced stereo 48 kHz audio, with startup underruns during initial loading and zero underruns across the subsequent 152,000 callbacks. The run logged no `[RED]` lines.

Build with `scripts/build_ipa_from_nsp.py --platform mac` and run the command it prints. Press A at the title screen and confirm save creation, enter an age, scroll to the bottom of the play-data notice to enable the choices, and select Decline for an offline test. Choose **Offline Play**, select **Marvel vs. Capcom 2: New Age of Heroes**, press Plus for **Training**, and confirm both teams.

## Open

The other six games in the collection, online play, the base NSP alone, and iOS gameplay remain untested. The final Mac app and iOS IPA were skipped.

## iPad community report

[Discussion #4230](https://github.com/seedds/nxnative/discussions/4230) reports **60 fps** on an 11-inch M4 iPad Pro (`iPad16,3`, 8 GB, iPadOS 27.2.1) from Dec 12–18 `main` (title, menu or intro only; gameplay remains untested).

## Closes at the start in 1.8.x (3decker-NX)

Reports #1905, #1906 (1.8.3) and #2297 (1.8.4): the game asks for a heap of 0xc9400000 bytes; with its modules that passed the 0xcd500000 the host promised, so the request was refused and the game used the null pointer it got. The host counts the heap against what it promised since 1.9.0 (c33f998a4). No report of this game has come from 1.9.0 or later, so whether it now starts is not known.
