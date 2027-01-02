# Metroid Prime 4: Beyond (`010019A01E2F2000`)

> **Cherry Native:** profile imported from Banana Native (`03effde7`) on 2026-12-19, not yet run in Cherry. Banana Native reports a start on Android; the status below is theirs.

Retro Studios' engine, SDK 19.3.15, NVN. The upstream 1.1.0 profile lists the
same main build that the Switch 2 Edition archive stores as its standalone base
snapshot. The exact build ID gates the profile. The upstream memory layout is
the 4 GiB reservation with a 3.25 GiB heap region.

## Shaders

The profile tables come from [nxnative](https://github.com/seedds/nxnative/tree/0adf5bbc6/dm/games/010019A01E2F2000).
The upstream set has 259,989 NVN shaders. The RFRM packs use 60-byte ADIR
entries and zstd MTRL resources. MaterialArchive.arc also carries an NVN2 chunk.
Check which format the Android run requests before making a selected library.

## Android bring-up

Android profile imported from branch commit `8d84fe869` with the upstream provenance above.
The Thor booted the exact Switch 2 Edition snapshot at about 60 fps on the system driver and Turnip with an existing compatible Vulkan library. A fresh full translation of the 259,989-shader library was outside this run.

- **Current:** The Switch 2 Edition base snapshot started on the system Vulkan
  driver and Turnip v27.0.0 R3 at about 60 fps. A longer Turnip run reached the
  opening narration and requested eight additional vertex and pixel shaders
  from `/Preload/DuplicateData.pak` and `/Preload/MPR4/PreloadMP4.pak`. Replaying
  that sequence with the expanded 3,549-shader library produced no missing
  shader requests.
- **Open:** Coverage after the opening sequence needs a full library and testing
  in gameplay.
- **Clean split:** The rebuilt embedded Android packer read all 121 targeted
  archives of the Switch 2 Edition on the Thor. The output tables matched the
  profile byte for byte. An on-device sample translated and validated 111
  shaders, including every compute and geometry shader in the profile. The
  launcher also finished Finding shaders and started full translation with
  streamed checkpoints. The Prepare process used about 2,500 mappings during
  that split and stayed alive through the transition.

## The crash at `main+0x115a2c`

[`patches.tsv`](patches.tsv) has one patch, from Peanuts Native's pull request [#1959](https://github.com/igawa6/peanuts-native/pull/1959) (beep124214eaw, GPL-3.0-or-later), its row for 1.1.0.

- **Cause:** the game keeps three GPU frame timer slots. When the GPU is so far behind that all three are still in use, it takes a fourth from an empty list, reads and writes the memory before the list and closes with SIGSEGV on its graphics thread.
- **Patch:** `main+0x1159f8` returns before it takes a slot when the count is 0, so that frame has no GPU timer. With a free slot the same instructions run as before.
- **Evidence:** the pull request's author had the crash in 3 of 4 sessions and none in sessions of about 56, 51 and 4 minutes with the patch (HONOR with an Adreno 840, 16 GB, Turnip Gen8 V39). In 3decker-NX, reports 623 (1.7.2, TurnipZ v0.5.0) and 628 (1.7.1, Turnip T31v2), both AYN Thor with 1.1.0, end at this instruction on that thread.
- **Not checked:** no run of 3decker-NX with the patch yet. The game's other faults (memory, missing pipelines on Qualcomm's driver) are not touched.

## A copy of the depth that is missing (3decker-NX, open)

Report #2082 (Adreno 850) has `texture → buffer copy of a packed depth-stencil texture (format 0x35) is not on Vulkan yet`. Both Switch 1 engines lack that copy (`vka_exec.c`); the Switch 2 engine has it (`ds_layout`, `vka_dspack.comp`). It is the only report seen with that line. A guess, not shown: the scanner that only marks what is very near (#1169, #7872) may read the depth through it. What would settle it is whether #7872's whole log has the line.

## Found on this game

- Range reads for RFRM packs in packed dumps.
- A large shader split exhausts Android's memory mappings occurred during a cold scan of the Switch 2 Edition on the Thor. The process had 63,157 mappings against a limit of 65,530 while system RAM was still available. With the allocator change, the complete extraction used about 342 mappings during the scan.

## Shader files read by Prepare (3decker-NX)

[`shader_files.tsv`](shader_files.tsv) lists the 146 RomFS files a full scan found shaders in, 25 more than `shader_map.tsv` names. From [BananaNative](https://github.com/Kaoz625/BananaNative/commit/72566c7ee) (Wick3dPhant0m, MIT), measured on an AYN Thor; its `shader_map.tsv`, `shader_pairs.tsv` and `shader_facts.tsv` are byte for byte the ones here.

It helps only when a dump's first, short scan would miss a pairing and every file would be read again: the short scan then reads these files too. A result that differs from the profile's tables still leads to the full scan. **Not run in 3decker-NX yet.**
