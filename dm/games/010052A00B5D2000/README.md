# LEGO Harry Potter Collection (`010052A00B5D2000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010052A00B5D2000) (e693bb89, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening of Years 1-4, and the first playable place of Years 5-7 with both characters. ibuhs played Years 1-4 for 16 minutes on an iPhone with a port of this profile.
>
> - The updates 1.0.1 (`v65536`) and 1.0.2 (`v131072`) are accepted. Nobody here has seen the files of either.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `package` left out: the newest version taken is 1.0.2, in the row below.
> - Added here (`build v131072`): the update 1.0.2 has the same main and the same 7,294 shaders, by ibuhs/LegoHarryPotterCollectioniOS (MIT); its sdk's build ID is not known here.
> - Added here (`package v131072`): the newest version taken; its main is the one of 1.0.1, so nothing else changes.
> - We do not have this game: it has never run in this app. **Not checked:** that Prepare finds the 7,294 shaders in the real archives, that they draw right, sound, saves, both games' levels, two players.
> - The readers of its archives (`dm/gfx/tools/datnx.py`, `ssr_datnx.py`, `ssr_pkd.py`) were tried with files made for the tests, not with the game's.
> - **Quit To Launcher:** ibuhs's port closed there after 16 minutes of Years 1–4 on an iPhone. The host clears the pointer ibuhs found before that module's clean-up (`dm/host/hle_ro.c` `nro_fini_null`). Seen working by ibuhs on a Mac only.
> - **Depth mode:** the notes below say warnings came when the game replaces its NVN device. This app's engine takes the depth mode from the last device that set it; whether that is right here was not checked.
> - The list of pipelines (`pso_manifest.tsv`) is nxnative's of 55bd0d91 (MIT).

Update 1.0.1 (`v65536`) uses Nintendo SDK 5.4.0 and NVN. The collection launcher, Years 1–4, and Years 5–7 each load as an NRO.

## What it needs

- The [profile](game.tsv) loads `main` and `sdk`. The packer collects all three NROs through the RomFS registration file. The NPDM declares zero system resource. The game opens a 3.14 GiB heap in the 3.25 GiB heap region, and the launcher and both games set zero-to-one depth.
- The shader split finds 7,294 unique keys. The four `.DATNX` archives provide 1,469 Years 1–4 and 5,440 Years 5–7 shaders. The NROs contribute 372 shaders and the launcher pack contributes 13. All 7,294 shaders compile for Mac and iOS.

## Found on this game

- **Resolved** — [TT Games / Double Eleven DATNX gameplay shaders](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#tt-games--double-eleven-datnx-gameplay-shaders-are-missing) and [uncompressed launcher pack members](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#uncompressed-pkdswitch-members).
- **Resolved** — [Depth mode warnings when the game replaces its NVN device](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#depth-mode-reset-across-nvndeviceinitialize).

## Mac playtest

In the collection launcher, select the left cover for Years 1–4 or the right cover for Years 5–7, then press **A**. At the game's title screen, press **A**, choose **New Game**, then choose and confirm a save slot. The opening cinematic plays before the first level.

On an Apple M6 running macOS 27.2.1, Years 1–4 rendered the opening cinematic and Years 5–7 reached the playable playground with both characters, scenery and HUD. Both games wrote local saves and produced non-silent audio. The tests used a 256 MiB alias region, matching the profile's iOS layout.

## Open

- Playable levels in Years 1–4, later levels in Years 5–7, local co-op, and iPhone and iPad gameplay.
