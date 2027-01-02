# Minecraft Dungeons (`01006C100EC08000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/77) (f13eb3c, by Filip722, GPL-3.0-only; first posted as peanuts-native #1400). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native with an AYN Thor.
>
> - Only the update 1.17.0.0 (`v1769472`) is accepted: give Prepare the base game and that update.
> - Only the start without internet was played: Squid Coast, about 10 minutes. Playing online and the add-ons were not tried.
> - Use Turnip: with Qualcomm's own driver the author's runs crashed or drew the hero and the scenery wrong. Nobody has reported a Mali phone.
> - `pso_manifest.tsv` holds the programs [nxnative](https://github.com/seedds/nxnative)'s players recorded for this same version (MIT; `dm/tools/recorded_programs.py`): the preparing step before the first start compiles them.
> - The reader of its early version 8 paks, the version 1 shader archives and the decoder tables its Opus voices need were already here.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 15 reports of 4 or 5 stars from 8 device models** (Adreno 830, Mali-G720 MC8, Adreno 740, Adreno 660, Adreno 720), app 1.8.1 to 2.1.5. The longest run is of 46 minutes. The last 8: #3555, #3768, #4181, #6473, #6529, #6569, #7447, #8146.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 2 reports**: 1 of wrong graphics, 1 that it is slow. 2 device models sent only problems.

## Status

On Turnip, 613.7 seconds of movement and combat in Squid Coast at the 60 fps cap completed without a recorded crash. The median display interval was 16.675 ms. Separate short runs measured median and longest display intervals of 33.360 and 33.375 ms at 30 fps, and 16.681 and 16.690 ms at 60 fps. The same movement input reached comparable positions at both caps. The profile defaults to 60 fps and also offers 30 and Game owned.

## Tested on

AYN Thor, Snapdragon 8 Gen 2 (QCS8550 / Adreno 740), 12 GB, Android 13. Turnip 27.0.0-R2 gameplay and short Qualcomm system driver diagnostics, by the profile's author.

## Builds

Switch update 1.17.0.0 (`v1769472`), main build `13f573e3017996e41e3018a128ea6944`. Unreal Engine 4.22, Nintendo SDK 7.7.0 and NVN. The author's full and targeted splits found 14,903 NVN shaders and gave the same tables byte for byte. Seven add-ons exist for this version; nxnative notes that they are licences for content already in the game's files.

## Open

- The Qualcomm system driver (build `69e13475cb`, version `0x802a4035`) crashed in `vkCmdPushDescriptorSetKHR` on reaching Squid Coast. With `DM_VK_PUSH_DESC=0` the game survived 26 seconds of movement but drew the player and some scenery incorrectly.
- Freezes around its videos were reported to Peanuts Native (#1762, open there).
- Online play, the add-ons, later missions and Mali phones.
