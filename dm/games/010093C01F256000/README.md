# MOBILE SUIT GUNDAM SEED BATTLE DESTINY REMASTERED (`010093C01F256000`)

> **3decker-NX:** profile from [Toakhorizone's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/944b9cc5/dm/games/010093C01F256000) (944b9cc5, by Toakhorizone; GPL-3.0-or-later). **Most reports say it closes (1 that it works, 3 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - `aspect_plan` left out: its wide picture is code of another loader: the game keeps the Switch's shape.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 750), app 2.1.0. The longest run is of 6 minutes. #6492.
- **Problems: 3 reports**: 3 that it closed or got stuck. 1 device model sent only problems.

<!-- GANUPI: a Ganupi Native profile and note (Banana Native and Peanuts Native have none for this title). -->

## Status

**Plays (Android): the first mission runs at 30 frames a second.** The memory rows of `game.tsv` are Stray's, the same engine and SDK 17, and held as far as it was run.

## Tested on

- Lenovo TB323FU (Snapdragon 8 Elite Gen 5, Adreno 840), Android, Turnip v27.0.0-R4, 2026-12-24, Ganupi Native 1.3.8.1: the notices, the title and the pilot creation page with the text keyboard, 30 frames a second (60 shown with frame generation), no `[RED]` line.
- The same tablet, driver Ganupi_840 (Turnip 27.0.0-devel, Mesa main), 2026-12-28, Ganupi Native 1.4.0.1: a new pilot, a partner, the first mission (Mobile Suit Operation Manual): the opening flight, moving, shooting, the saber, the pause page. 28 to 30 frames a second (54 to 60 shown), GPU 21 to 24 ms a frame with frame generation (7 to 8 ms of it for the display and generated frames).

## Shadow maps on Turnip

Without the option below the first mission stopped the game at its first 3D frame, every time (`GPU hang: vkWaitSemaphores -4`, the device lost). The submission that hung is the depth-only one: 208 draws into a D16 shadow map of 8192x2048, which the game makes, clears and draws in that same frame. Dropping every compute dispatch, every geometry shader draw or every draw with a pixel shader did not help, and neither did `TU_DEBUG=sysmem`; dropping every draw did, and so did `TU_DEBUG=nolrz` and `TU_DEBUG=nolrzfc` (one run each into the mission). So it is Turnip's fast clear of its low-resolution depth buffer, and `DM_VK_TU_NOLRZFC` turns only that off: always on for this game in Ganupi, read by Turnip alone. The case is close to [Turnip hangs in the first 3D frame of a cold run](../../../peanuts-docs/reference/rendering.md#turnip-hangs-in-the-first-3d-frame-of-a-cold-run), whose fix (the image's first clear in the pass's own command buffer) was in place here.

## Builds

Base game (`v0`, 1.0.0), SDK 17.5.1. Unreal Engine 4.27 (project `life`) on NVN, CRIWARE sound and movies. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Shaders

One version 11 pak with an encrypted index (`dm/gfx/tools/uepak.py` reads it) holds two shader code archives, global and game: 8,408 shaders (1,468 vertex, 6,212 pixel, 36 geometry, 692 compute).

## Open

- Battles with enemies and later missions, movies, sound by ear, Qualcomm's driver, long play.
- The cause in Turnip of the lost device (above).
- 60 frames a second: the game caps itself at 30 (`rhi.syncinterval=2` in `BaseSwitchDeviceProfiles.ini`, `bUseFixedFrameRate=False`), so `fps_target 60` is the row to try; the speed of a battle must be compared at both.

<!-- GANUPI begin: picture shapes -->
## Picture shapes (Android)

Game settings > Display offers **Fill the screen** on 20 `aspect_plan` rows; `game.tsv` tells what they do. The camera keeps the width of the view, so a taller screen shows more above and below; the size the game renders at does not change.

Seen on a Lenovo TB323FU (3040x1904, 1.6:1) on 2026-12-28: title, menus, pilot and partner pages, the loading pages, the opening flight of the first mission, moving, shooting and the saber, the HUD and the pause page over the whole screen; the 3D in its right shape. Menus and the HUD are drawn about 11 % taller. Open: later missions, and a screen wider than 16:9 (the rows are written for it, none was tried).
<!-- GANUPI end -->

## Mali phones of 8 GB: memory

- **Closed by Android for memory (#7264, #7269, #7277, Mali-G610 MC6, 2.1.2, `lmkd`) with 2,478, 1,994 and 1,889 MiB of images;** in #7264 they started at 405 MiB. Its textures are BC with the `SPARSE` flag (formats 0x48 and 0x4b, flags 0x20), which the Mali engine unpacks. Some of them are normal maps (0x4b), which stay unpacked. No log of an Adreno phone to compare with. Android phones with more memory, or with an Adreno GPU, are as before.
  - Since 2.1.8 the app keeps its colour textures as ASTC on Mali phones of 8 GB or less (`MemLevel.maliTextures`, `DM_VK_MALI_TEX_OUTPUT=1`; why it needs 2.1.8's engine: [Demon Slayer](../0100309016E7A000/README.md)). Nothing has to be prepared again. Normal maps and HDR textures stay unpacked, so the saving is not known. **Not run on a phone:** check the `memory:` line ("N textures as ASTC: X MiB instead of Y"), the picture, and how long a load takes. `DM_VK_MALI_TEX_OUTPUT=0` in Extra environment turns it off.
