# Alba: A Wildlife Adventure (`01007FB013B10000`)

> **3decker-NX, 2026-12-27:** also takes 1.0.1 (`v65536`), its build from [peanuts-native](https://github.com/igawa6/peanuts-native/pull/1230) (2ad9cdc4, GPL-3.0-or-later), not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.2.3 stays as it is.

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01007FB013B10000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the beach introduction and its movement tutorial.
>
> - Only the base game 1.2.3 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `fps_target` is left out: nxnative's rule for it is not in this app, so the game keeps its own frame rate.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The base release, version 1.2.3 (`v0`), uses Unity 2019.4.13f1 IL2CPP, Nintendo SDK 10.4.1 and NVN. The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The shared SDK rewriter matches the address-region node area and large-region alignment functions. Alba needs no game-code patch. [Game profile](game.tsv) · [SDK address regions](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)

## Memory and shaders

The NPDM requests 16 MiB of system resources. Unity reserved 3.14 GiB through StandardAllocator with the stock application pool. Its address reservations reached alias +3.31 GiB during the startup check and +3.41 GiB at the beach. The Mac playtest used the profile's 4.375 GiB alias region and 256 MiB stack region.

The shader split found 9,060 stages in Unity's `Data/` assets and 11 in `main`. All 9,071 compiled for Mac with chain `25b5449adec0`. NVN selected near-zero depth. The host prepared all 181 render pipelines and one compute pipeline recorded from startup through the opening beach tutorial. [Prewarm list](https://github.com/seedds/nxnative/blob/main/dm/games/01007FB013B10000/pso_manifest.tsv.gz)

## Mac verification

Build with `scripts/build_ipa_from_nsp.py` and `--platform mac`, then run the command it prints with `DM_METAL_HUD=1`. From a fresh save, select **New Game** with A (J on the default keyboard map). The game created its first save slot, played the beach introduction and reached the **Move Alba** tutorial. Stereo audio output was active.

The first playtest's five-second shutdown limit interrupted the pipeline archive write. The repeat allowed the host to finish, verified left-stick movement on the beach and exited cleanly.

### Loading from the external drive

The loading screen paused for 13.5 seconds on the first boot from the X9 Pro and for up to 16.1 seconds on the repeat. In all three watchdog samples, Unity's preload manager was waiting for its async reader, which was in macOS `pread` reading `Data/data.unity3d`. Each boot recovered and reached gameplay.

A title-only check kept that 200 MiB asset resident in the Mac's file cache. It used the same 179 opening pipeline entries and an empty starting archive as the repeat. Frame 300 showed the title at 29.7 seconds with the asset resident and at 105.3 seconds on the drive-backed repeat. The resident run had zero watchdog stalls. The shipped profile uses ordinary file reads.

## Frame rate

Alba requests 30 FPS and two vsyncs per frame. The profile sets `fps_target 60`. The shared rewriter finds `Application.targetFrameRate` and `QualitySettings.vSyncCount` through Unity's internal-call registrations. The host sets them to 60 and one vsync and presents at that rate. `DM_FPS_TARGET=0` restores the game's own settings. [Unity frame-rate controls](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#unitys-vsynccount-and-targetframerate-found-through-the-internal-call-table)

On an Apple M4 Pro MacBook Pro (48 GB, macOS 27.2.1), the same development host ran both settings with audio, the Metal HUD, a 1920 × 1080 game image and a 2560 × 1440 drawable. Each run used the opening pipeline list and held `Data/data.unity3d` in the file cache to shorten loading. The rates count distinct Metal display timestamps with the window visible.

| Scene | Stock | 60 FPS profile |
|---|---:|---:|
| Title menu, 10 seconds | 30.0 FPS | 59.9 FPS |
| Standing on the opening beach, 10 seconds | 30.0 FPS | 60.0 FPS |
| Holding the left stick right on the beach, 1.25 seconds | 29.6 FPS | 59.2 FPS |

The median interval on the beach fell from 33.33 to 16.67 ms. From the same **Move Alba** starting point, the 1.25-second input moved the umbrella's left edge 224 pixels across the image at stock and 222 at 60 FPS while the camera followed Alba. The stock run used for that movement comparison continued on the host clock while its window was covered.

An earlier 60 FPS menu sample averaged 49.5 FPS following a screenshot. The display callback took 969 ms at capture. The beach run also had a 383 ms gap after the stick was released. The original drive-backed stock tests measured 27.8–29.6 FPS at the title and 29.3–30.0 FPS on the beach.

Later gameplay, save reload and iOS runtime remain unverified. Final Mac app and iOS IPA builds were skipped.
