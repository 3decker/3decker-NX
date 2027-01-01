# Enter the Gungeon (`01009D60076F6000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01009D60076F6000) (2c959ba6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the Breach, 60 fps; no combat.
>
> - Only the updates 2.1.92 (`v983040`) and 2.1.93 (`v1048576`) are accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

> **3decker-NX, 2027-01-01:** also takes 2.1.93 (`v1048576`), its build from [romeperotti2990/peanuts-native](https://github.com/romeperotti2990/peanuts-native/tree/460f0afb) (GPL-3.0-or-later; pull request #4349 of igawa6/peanuts-native), the same code files as 2.1.92. Its author played it on an AYN Thor at 60 fps with another app; not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 2.1.92 stays as it is, with nothing to prepare again.

The [profile](game.tsv) registers Switch update 2.1.92 (`v983040`) over the base game. It uses Unity 2017.4.3f1 IL2CPP, Wwise, Nintendo SDK 4.5.0 and NVN 53.313. The title screen displays 2.1.9.

## Found on this game

- The NPDM declares zero system resource. Unity requested a 3.14 GiB heap in the 3.25 GiB region. The rewriter found no direct references to `ALLOC_BUCKET` and left the allocator intact. The opening also ran with the profile's 256 MiB alias region enforced on the Mac.
- Unity selects near-zero depth at startup, so `depth_mode zero` matches offline pipelines to the game's vertex entry point. The splitter found 2,629 shaders in `Data` and four in `main`. All 2,633 Mac stages built with no unresolved binding slots. The [prewarm list](https://github.com/seedds/nxnative/blob/main/dm/games/01009D60076F6000/pso_manifest.tsv.gz) already covered 74 pipelines.

## Mac verification

On 2026-12-23 the Mac development build reached the Breach with the Marine on an Apple M4 Pro (macOS 27.3.1, Metal 32023.928). Standing still in the hub at 1920×1080 with the Metal HUD and audio on, the game displayed **60.0 fps** at stock pacing. Frames 2,101–2,700 took 10.000 seconds on screen with no drops. The median and 99th percentile display intervals were both 16.67 ms.

The first provisional run logged 236 ms of audio underruns during startup. Neither run with the registered profile repeated them or logged a runtime `[RED]` error. Combat, later chambers and iOS remain untested. Final Mac and iOS packages were skipped.

## Running on the Mac

Run [the NSP script](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) on the game folder with `--platform mac` and use the printed command. Press **A** (**J** on the keyboard) to skip the intro, choose **Play**, then confirm **The Marine** to enter the Breach.
