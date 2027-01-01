# Avatar Legends: The Fighting Game (`0100CBB027BA4000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100CBB027BA4000) (7d6b20c2, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: a whole offline round, 60 fps.
>
> - Only the update 1.0.5 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

The [profile](game.tsv) registers the Switch update 1.0.5 (`v327680`, game build 6682) over the base NSP. The Abare Engine renders through bgfx's NVN backend and uses FMOD for audio. Nintendo SDK 21.4.1 provides the services and `subsdk1` provides the movie library.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 610), app 2.1.4. The longest run is of 2 minutes. #7735.
- **Problems: 8 reports**: 7 that it closed or got stuck, 1 of wrong graphics. 3 device models sent only problems.

## Offline startup

The game scans `rom:/nro/` and aborts (`Result 0x216`) if NRR registration or NRO loading fails. In 1.0.5, `Main.nrr` registers `nro/EOSSDK-Switch-Shipping.nro` (the load loop excludes the four Kitt modules). The host now collects and loads registered online SDK NROs while keeping them offline through the network/SSL/account stubs, so 1.0.5 loads `EOSSDK-Switch-Shipping.nro` (53 imports bound) and boots without any game patch (retiring the previous build-bound cut). [Online SDKs in NROs](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#online-sdks-in-nros)

## Memory and shaders

- `nninitStartup` requests a 60 GiB `StandardAllocator` region. The existing host gate reduced it to 4.06 GiB when booted on the Mac with the profile's 4.375 GiB alias region. The SDK's matched node-area cut leaves 64 MiB at the front of that region. [StandardAllocator sizing](../../../peanuts-docs/reference/memory.md#standardallocators-over-12-to-62-gb-of-address-space)
- The shared splitter generated the shader map from 237 stages in `main` and 13 in the RomFS NROs. All 250 stages built with Metal 32023.922 on chain `cb83384d4e4b`, with zero unresolved binding slots. The 13 pairs in the generated pair table provide vertex padding coverage.

## Mac verification

The HUD-enabled Mac development runs on Apple M6 with macOS 27.2.1 (26B131) and Xcode 27.2 (27B52) rendered the startup movies and first-run setup with both the default Mac alias region and the profile's smaller region. The game wrote a local save.

After first-run setup, a windowed offline match with the default Mac layout reached Aang versus CPU Korra on Air Temple Island and played through a round finish. The fighters, stage, hit effects and match HUD rendered. The 300-frame gameplay sample ending at frame 6,000 measured 16.67 ms median and 16.70 ms p95 frame time. The run logged zero audio underruns or runtime `[RED]` lines through the match.

On a Mac keyboard, J is Switch A. On first launch, choose a language. The license screen uses the right arrow for the next page.

## Open

- Other fighters, stages and modes remain untested. Online play depends on EOS.
- Final Mac app and iOS IPA builds were skipped. Standalone `v0` and iPhone and iPad gameplay remain untested.

## iPad community report

[Discussion #4230](https://github.com/seedds/nxnative/discussions/4230) reports a short check of unregistered build 1.0.1 on an 11-inch M4 iPad Pro (`iPad16,3`, 8 GB, iPadOS 27.2.1) from Dec 12–18 `main`: **60 fps** in a training fight. Longer play remains untested.
