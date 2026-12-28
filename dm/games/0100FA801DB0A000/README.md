# PARANORMASIGHT: The Mermaid's Curse (`0100FA801DB0A000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100FA801DB0A000) (25322e11, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the title and the opening dialogue, 60 fps.
>
> - Only the update 1.1.1 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.1.1 (`v131072`) over the base NSP. It uses Unity 6000.0.46f1 IL2CPP, FMOD, Nintendo SDK 19.3.13 and NVN. The [profile](game.tsv) loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk` through the shared host and rewriter.

## What it needs

- The NPDM declares 16 MiB of system resource. Unity reserves and maps its own memory in the alias region. The existing SDK-wide rule matches `AddressRegionManager` at `sdk+0x1423fc` and `sdk+0x142468`. The startup region check reached alias +1.61 GiB of the profile's 4.375 GiB. [The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)
- The game selects near-zero NVN depth. The profile uses the same mode for the prebuilt pipelines.

## Found on this game

- Thirty-eight bundles under `Data/StreamingAssets/` have prefixes from 64 to 190 bytes and up to three trailing zero bytes. The initial split found 2,307 stages and the Mac run logged four missing keys. All four are variants of `Custom/ChrObjectShaderRT` in those bundles, including in `a052`. The complete split finds 2,421 stages, all of which compiled on the Mac. [UnityFS bundles with a short prefix](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#unityfs-bundles-with-a-short-prefix)

## Mac test

An Apple M6 Mac mini running macOS 27.2.1 and Xcode 27.2 (27B52) reached the title, started a new game and advanced the opening Storyteller dialogue with the Metal HUD enabled. The 69-second run logged no red diagnostics, crashes or audio underruns. In the dialogue, a 300-frame sample had a median frame time of 16.67 ms and a p95 of 16.75 ms. The last address-region sample reached alias +1.82 GiB with the profile's 4.375 GiB region enforced.

Build for development with `scripts/build_ipa_from_nsp.py <game folder> -k <prod.keys> --platform mac` and run the printed command with `DM_METAL_HUD=1`. Select **Start Game** at the title and press Switch A (J on the Mac keyboard) to advance the dialogue.

## Open

Later chapters, save reload, the standalone base version and iOS gameplay remain untested. Final Mac app packaging and the iOS build were skipped.
