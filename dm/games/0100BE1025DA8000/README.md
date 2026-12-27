# Opus Magnum: Complete Edition (`0100BE1025DA8000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100BE1025DA8000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: Imperial University and the first lesson's puzzle board, 60 fps.
>
> - Only the update 1.4.1 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.4.1 (`v327680`) over the base NSP, on Unity 6000.0.58f2 IL2CPP with FMOD, Nintendo SDK 20.5.19 and NVN 55.15. The [profile](game.tsv) loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk` through the shared rewriter and host.

## Profile and shaders

- The NPDM requests 16 MiB of system resource. Unity allocates virtual address regions without setting a heap. The game reached 1.66 GiB into the alias region during startup and 1.78 GiB at the introduction board, within the profile's 4.375 GiB alias region. The SDK build also used by [BALL x PIT](../010086A022444000/README.md) matches the existing [SDK node-area cut](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area).
- The game sets NVN's near depth to zero, which the profile also uses for offline pipeline bases. The shared shader splitter found 6,843 stages in total, 6,832 in Unity assets under `Data/` and 11 embedded in `main`. All compiled for the Mac with Xcode 27.2 (27B52).

## Mac playtest

On an Apple M6 with macOS 27.2.1 (26B131), a fresh save reached Imperial University, rendered the Transmutation Lab Rules and opened the **Lesson: Introduction** puzzle board. The game accepted controller input and opened stereo audio output. The standing board ran at about 60 fps, with a median frame time of 16.7 ms. The playtest used the profile's smaller alias layout. A second boot with the default Mac layout reached Imperial University. Both runs logged zero runtime errors.

Build with `scripts/build_ipa_from_nsp.py --platform mac` and run the command it prints. Open **Transmutation Lab Rules** with A, then close it and select **Lesson: Introduction**. If the leaderboard error appears, choose **Continue** to play offline. Open **New Solution 1** with A.

## Open

- Online leaderboards are unverified. The first leaderboard request showed an error in the offline host.
- Solving puzzles, later chapters, the base NSP on its own, and iOS gameplay remain untested. The final Mac app and iOS IPA were skipped.
