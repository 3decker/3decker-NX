# LEGO Star Wars: The Skywalker Saga (`010042D00D900000`)

> **3decker-NX:** imported with the Polar profiles, not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

Update 1.10.0 (v589824), Nintendo SDK 12.3.6, Traveller's Tales' engine, NVN. On an M4 Pro with macOS 27.2.1, the game reaches Episode IV, “Boarding Party.” The corridor, characters, in-game text and subtitles render. The host plays audio and reloads a save in the first slot.

## What it needs

- [The profile](game.tsv) loads `main`, `subsdk1` for movies and `sdk`. The NPDM declares zero system resource. The game opens a 3.13 GiB heap in the 3.25 GiB guest heap region. The game sets an upper-left window origin and zero-to-one depth. `depth_mode zero` supplies that depth mode to pipeline prebuilds.
- [The base and update shader map](shader_map.tsv) covers 667 executable shaders and 97,648 RomFS shaders. With the 17 supplied add-ons, the NSP script derives a map with 984 more shader keys. All 99,299 shaders built for Mac on `e641898384f7`.

## Frame rate

- [The profile](game.tsv) uses `fps_target 60` and `present_interval display`. The game asks NVN to present every two refreshes. The existing host pacing mode presents once per refresh at 60 Hz and the game's updates follow elapsed time. The player's **Frame rate** setting can select 30 fps.
- On the M4 Pro with a 60 Hz display, the stationary Boarding Party corridor went from a median 33.34 ms per frame with the original profile to 16.67 ms with display pacing. The title montage reached the same scenes at six matched wall-clock checkpoints between 52 and 146 seconds after the first present in the 30 and 60 fps Mac apps.

## Found on this game

- **Resolved** — [The phone's Prepare skips the Oodle decoder for TT Games DAT archives](../../../peanuts-docs/reference/packing.md): `OodleNeed` now recognizes the `GAME*.DAT` ROM marker, so Prepare starts `OodleService` for the CC4 DAT shader members. GitHub issue #1.
- **Resolved** — [TT Games DAT and executable shaders](../../../peanuts-docs/reference/packing.md): the readers are in 3decker-NX since 2.0.0 (`ttcc4.py`, `ttdat_programs`; until then this app could not prepare the game), so Prepare's split opens the CC4 DAT indices and the loose control sections of the 1.10.0 `.nup` (the packer's `DM_OODLE_OOZ` worker on a PC, `OodleService` on the phone). Upstream also resolves [DFLT-compressed add-on shaders](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#dflt-shader-members-in-tt-games-dlc); this snapshot has no add-ons.
- **Resolved** — [Float views for integer buffer images](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#float-views-for-integer-buffer-images) and [Source-only blending on floating-point targets](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#source-only-blending-on-floating-point-targets). The latter restored the 3D picture after the opening crawl.
- **Resolved** — [GPU copy destinations in protected pool chunks](https://github.com/seedds/nxnative/blob/main/docs/reference/nvn-objects.md#gpu-writes-dropped-by-a-pool-buffer-made-over-write-protected-pages), [3D copies mirrored to texture storage](../../../peanuts-docs/reference/nvn-objects.md#gpu-copies-into-textures-uploaded-from-their-storage), and [Buffer copies over the storage of textures uploaded from it](https://github.com/seedds/nxnative/blob/main/docs/reference/nvn-objects.md#buffer-copies-over-the-storage-of-textures-uploaded-from-it), found during earlier bring-ups.
- **Resolved (Android)** — [Identity float blending and integer buffer-image float views on the Vulkan replay (Android)](../../../peanuts-docs/reference/rendering.md), [GPU copies into storage-backed textures and linear/layout cache keys on the Vulkan replay (Android)](../../../peanuts-docs/reference/nvn-objects.md), and [Multi-segment pool placement spans on part-placed pools (Android)](../../../peanuts-docs/reference/nvn-objects.md): resolved the title-screen NaN blob and black vignette ring, popup/logo/cloth rainbow static, striped font glyphs and saber glows, and `lies across … parts` warnings.

- **In testing (Android)** — [characters and objects lit white](../../../peanuts-docs/reference/rendering.md#characters-and-objects-lit-white-copies-into-a-3d-texture-were-not-in-its-storage-android): the light volumes' slices now reach their storage, and so do the two 4096x4096 levels one group over the device's limit (`DM_VK_B2T_GRID`). The "3D copies mirrored" entry above was the Mac host's only. Not run with the game on a phone.
- **In testing** — compute shaders of `main` that a pack lacked: [Loose compute programs in main that only the map can tell apart](../../../peanuts-docs/reference/shaders.md#loose-compute-programs-in-main-that-only-the-map-can-tell-apart). `f09e2f1235f909b1` (`main+0xadd67e0`; report #3873, a pack made by 2.0.0) and `9a6b21facc9b346d` (`main+0xad1792c`; as the player of report #3758 read it in their log, app and pack 2.0.2) are asked for and not in the library, so what they compute is skipped. Whether that is the wrong picture of those reports is not known. Prepared packs need a Quick update; not run with the game.

- **In testing** — black screen from the start with a downloaded cheat list, every cheat off (reports #6921 and #7275, 2.1.1, one phone model): the list's "master code" is another version's and ran all the same. Since 2.1.4 it waits for a cheat; the eight codes listed for 1.10.0 by mistake now stay off ([A master code with no cheat on](../../../peanuts-docs/reference/cheats.md#a-master-code-with-no-cheat-on)). Nothing to prepare again. Not run on a phone.
- **Open** — #8367 (2.1.7, Adreno 825, Turnip Gen8 V41, resolution 0.75x): wrong colours in a cutscene; its log shows no error, and which cutscene is not known. #7793 (2.1.4, Adreno 810, 8 GB): the GPU needs 26 to 33 ms a frame with the phone at thermal status 3; that is heat and GPU load, not a fault in the log.

## Mac validation

Build with `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac-app --gpu none --no-prebake` and open the app. Start a new game, select Episode IV, and continue to the “Boarding Party” corridor. From a save made there, use Continue Game and confirm the first slot.

## Android

The profile is in `android/app/gradle.properties`' `nxGames` and in the APK build workflows. Tested on realme RMX3371 (Adreno 650, Android 14, Turnip v27.0.0-R3, `b71f8f0a`, 2026-11-26): the game reaches gameplay at ~27–32 fps (1,299 MiB footprint, 20,565+ frames), renders the title, opening crawl, and 3D/UI scenes cleanly with 0 missing shaders (98,315 prebuilt in the pack), and saves cleanly. The user's `.nup` holds base v589824 (1.10.0) only: its `main` (`ec593a5f9552100a9fe95c4ca9e34873`), `sdk` (`26dfae95ca29ae3c49dfd84d69f8b7fd`) and `subsdk1` (`c21e6cdb086c7734345cb677057749f0`) build IDs match the registered build row, so Prepare can use it directly. The 17 add-ons the Mac notes used are not in that snapshot. The profile reserves a 4 GiB guest region and opens a 3.13 GiB heap.

## Open

- Later chapters, local co-op and iOS gameplay await testing.
- Android: brief missing draws during first-time async pipeline compilation (`DM_VK_PSO_ASYNC=2`) disappear once pipelines are cached; one un-reproduced `SIGSEGV` at `main+0x600040` on `Render` reading guest heap (`0x408bb19cc8`) after ~10 minutes did not recur on retest.
- **Parts of the picture missing or black in some phones (3decker-NX, 2027-01-01):** #1713 (72 % of the draws skipped, over 20 shaders not in the library), #4206 (118 of 225 draws a frame, black) and #333 (1,410 of 2,055). In #1713 the cause is the prepared game, which lacks shaders, and the app blamed the GPU driver; now the notice says to prepare it again. In the other two it is probable, not proven: their logs do not hold those lines.
