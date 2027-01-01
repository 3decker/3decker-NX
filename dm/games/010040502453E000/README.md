# Vampire Crawlers (`010040502453E000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010040502453E000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the opening.
>
> - Only the update 1.5.1 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update v1.5.1 (`v262144`) uses Unity 6000.0.62f1 IL2CPP with FMOD, Nintendo SDK 20.5.19 and NVN.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 3 reports of 4 or 5 stars from 1 device model** (Adreno 740), app 2.0.6 to 2.1.0. The longest run is of 30 minutes. #5695, #6695, #6802.
- No report of a problem.

## What it needs

- The profile loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The packer collects and rewrites `Plugins/cimgui.nro`, and the game registers its `dynamic.nrr` at startup. [Profile](game.tsv)
- The NPDM declares 16 MiB of system resource. The common SDK node-area rule matched, and Unity's live regions reached +2.11 GiB in the opening with the profile's 4.375 GiB alias limit enforced. The optional `ALLOC_BUCKET` matcher left the allocator's reservation intact because the name reference did not load `x1` directly. The opening fit with the original reservation. [SDK address-region rules](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)
- The game sets NVN near depth to zero. The offline pipeline prebuild uses that mode to select the same vertex entry as live draws.

## Mac controls

Run `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac`, then run the command it prints. A fresh save reaches the opening crawl after the intro. `J` maps to the Switch A button. Set `DM_METAL_HUD=1` to show the Metal HUD.

## Mac validation

- On 2026-12-02, the development build compiled all 3,337 shader stages with zero unresolved bindings using Xcode 27.2 (Metal `32023.922`, `metalfe-32023.922.4`). The pipeline prebuild produced 1,616 bases with zero failures and deferred 13 pairs to live draws.
- A brief windowed run on an Apple M6 Mac mini with macOS 27.2.1 rendered the intro and opening crawl at 1920×1080 and about 60 fps. The 85-second run with the prepared archive had zero runtime `[RED]` lines, zero underruns across 16,000 reported stereo audio callbacks, and a clean exit. Resident memory settled around 1,905 MB. A separate run with an empty archive had audio underruns during startup pipeline compilation. Audio settled once compilation completed.

The standalone base version, later gameplay, save reload and iOS device testing remain unverified. The final Mac app and iOS builds were skipped.
