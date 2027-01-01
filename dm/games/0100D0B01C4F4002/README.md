# METAL GEAR SOLID 4: Guns of the Patriots

> **3decker-NX, 2027-01-01:** also takes 1.4.4 (`v393216`), the Japanese collection, its build from [seedds/nxnative](https://github.com/seedds/nxnative/tree/e6854355) (MIT): its `main` is the one of v0, and we have not run it. The flashback its story starts is another program of the collection, [`0100D0B01C4F4003`](../0100D0B01C4F4003/README.md), here for 1.4.4. Its author started it with the Japanese data installed and `-region jp -lan jp`; the `game_args` row here says `ww` and `en`. A game prepared from another version stays as it is.

> **3decker-NX, 2026-12-27:** also takes 1.4.1 (`v262144`), its build from [nx2android](https://github.com/shirai91/nx2android) (f78e3958, MIT), not run by us. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from v0 stays as it is.

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1619](https://github.com/igawa6/peanuts-native/pull/1619) (50557080, by stiben7; GPL-3.0-or-later). **Players' reports are mixed (2 that it works, 2 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal, Turnip T30: 60 fps.
>
> - Only the base game v0 is accepted, with no update.
> - This is the game itself, program 2 of the Master Collection Vol. 2, not its launcher.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

From **METAL GEAR SOLID: MASTER COLLECTION Vol. 2**, SDK 18. Konami's own engine on **NVN**, with Unity only in the collection's launcher. Base `v0`. Modules `main` and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 830), app 2.0.5 to 2.0.6. The longest run is of 34 minutes. #5410, #5451.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 2 reports**: 2 that it could not be prepared. 1 device model sent only problems.

## Status

- Boots and plays in English: I played it at 60 fps, 1080p docked and 720p handheld (2026-12-02), and Snake's suit and the rest draw right. A run of 2026-12-03 reached the frame loop at a median of 60.0 fps (49.5 to 60.1, 8 readings; frame time p50 16.64 ms), about 1.2 GB of memory, no `CRASH`.
- 60 fps by default and 30 as a choice (`fps_modes 30,60`): two cut rows in `patches.tsv` make the Switch path of the frame limit getter return 60 ([game-patches.md](../../../peanuts-docs/agents/game-patches.md)), with `present_interval display`. 30 works in my play.

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13), Mesa Turnip T30 (driver ID 18).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | not known | `3e7443aca182388f98e13069311fb51f` |

## Which program

The collection's application `0100D0B01C4F4000` is a Unity launcher (program 0). The game itself is **program 2** of the update, program ID `0100D0B01C4F4002` (about 17.5 GB), and the profile is keyed by that ID. The launcher starts the game with `oe::ExecuteProgram(2)`, which the host does not support, so the game is run directly from a dump folder holding program 2's `exefs` and `romfs`, with the collection's multilingual DLC (`0100D0B01C4F5001`, the `ww/` data) in the folder's `dlc`. The NSP importer reads program 0 only, so a dump folder of program 2 was made with a local change (see Open).

## English

The collection's launcher starts the game with `--region ww --lang en`, and the profile's `game_args` carries it. The game then mounts the DLC itself (`romdlc1:`) and reads `ww/dat_compressed.*`. Without the arguments it takes the Japanese data of the update (`config/mgs4.ini` has `region = jp`). Setting `region` to `ww` in the ini instead does not work: the game asks for `ww/dat_uncompressed.*`, which do not exist, and crashes.

## Shaders

998 shaders: 983 from the game's VPAK archives (`common/shaders/vfp_Switch.<n>.pak`, read by `ssr_vpak.py`) and 15 in `main`. The author's tables were made with an earlier reader, which is not in this app: their sources begin with `/vpak/`, so a split scans every file. Before `ssr_vpak.py` the split stopped (`the control magic appears in the code area`).

## Open

- The NSP importer does not read program 2, so a player cannot add the game yet.
- The game's speed at 60 is checked only on the opening, the menus and the first scenes, and frame times at 30 were not measured.
- Shaders may be missing in scenes not played; a missing one logs `[RED] vk: shader ... not in the library`.
- `NVN unimplemented function called: nvnQueueBuilderGetMemorySize` and `vk: buffer → texture copy of a packed depth-stencil texture (format 0x35) is not on Vulkan yet` are logged; neither was seen to change the picture.
- The Qualcomm system driver and other languages are not tested.
- The builds of the current update were not compared.

## Found on this game

- The VPAK shader archives: [Shaders reference](../../../peanuts-docs/reference/shaders.md) (Metal Gear Solid 4's VPAK shader archives).
