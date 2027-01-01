# DRAGON QUEST X Rise of the Five Tribes Offline (`0100E2E0152E4000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #106](https://github.com/davdxpx/peanuts-kits/pull/106) (404c83ba, by Gh107; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: one phone with Turnip: 27 minutes, close to 60 fps.
>
> - Only the update 2.0.1 (`v262144`) is accepted.
> - **Since 2.1.7 Prepare reads the Version 2 add-on's own shaders** (`ue_addon_containers` in `game.tsv`), when the player adds that add-on. Tried with files made for the test, not with the game nor on a phone.
> - Preparing with the add-on takes longer: its container is 6.1 GB. Without it nothing changes.
> - A game prepared before goes on playing. Only one that has the add-on is offered the update.

Version 2.0.1 (update v262144), SDK 13.3.0. Square Enix's ドラゴンクエストX 目覚めし五つの種族 オフライン, Unreal Engine 4.26.1 on NVN, with CRIWARE
sound and movies. Modules `main`, `subsdk0` (the movie library, NintendoSDK_movie) and `sdk`. The game is in Japanese only.

## Status

Work in progress. It boots, plays and saves at close to 60 fps on one phone with Turnip, in one session of 27 minutes, with some hitches
(Frame rate). The profile is still the survey's, and the `.pnk` itself has not been built on a device.

## Tested on

- 2026-12-23, vivo iPA2693 (SM8850, Adreno 840, 16 GB, Android 17), Turnip "Gen8 patched V41" (Mesa 27.0.0-devel, git-da3f9ea9b1): one
  session of 27 minutes, menus and loading included, with this profile built into a test app (Peanuts Native `dev` 1cce6793b) and a pack
  made on a PC. All add-ons were installed and the English translation was laid over the RomFS. The player reports that it works very well,
  with some stutter. The log has no `[RED]` line, no failed pipeline and no audio underrun. The game
  wrote a save and autosaves; loading them was not checked.
- On a Windows PC, with Peanuts Native `dev` d90eb7bf5: the full pack (`scripts/pack_android.py`) finished in 2,315 s. The three modules were
  rewritten with no `[RED]` line, and all 22,514 shaders translated: 27,632 SPIR-V modules, every one valid for
  `spirv-val --target-env vulkan1.3`, in a library of 180 MB. No add-on's own shaders are in it (Shaders).

## Builds

2.0.1, `main` build `13f322a6161f787c3f304a2ba385f202`. No other version is registered or was looked at. The dump was already merged with
its update.

## Files

- `Holiday/Content/Paks`: `pakchunk0-Switch` (`.ucas` 7.0 GB, `.pak` 1.5 GB) and `pakchunk1-Switch` (`.pak` 3.9 GB, `.ucas` 0.7 GB), with
  `global.utoc` / `.ucas`. The paks are version 11 with an encrypted index; the containers are TOC version 2, encrypted, Oodle in 1 MB blocks.

## Shaders

- 22,514 shaders: 19,580 pixel, 2,232 vertex, 663 compute and 39 geometry. They are inline in the cooked packages
  (`bShareMaterialShaderCode=False`), 20,940 of them first found in `pakchunk0-Switch.utoc`, and 1,574 in the pak's
  `Engine/GlobalShaderCache-GLSL_SWITCH.bin`. There is no shader code archive.
- The full split took 86 s (`J=8`), with the ooz worker (`DM_OODLE_OOZ`). The targeted split (`DM_SPLIT_TARGETED=1`) gives the same four
  tables byte for byte.
- **The Version 2 add-on's own shaders are not in the tables.** `pakchunk2-Switch.utoc` of add-on 1 holds 1,929 shaders, and 1,133 of them
  (1,047 pixel, 86 vertex) are in no other file. The split reads containers only in a folder whose pak has shaders inline, and this
  add-on's pak has none, so it passes the folder over. The rows are left out on purpose: a split that cannot find a row of the
  table stops the build. 3decker-NX 2.1.7 reads them from the player's add-on (`addon_containers` in `dm/gfx/tools/shader_split.py`);
  the tables here stay without them, so a game without the add-on is as before.

## Memory

- `mem_reserve` and `mem_alias` are the survey's guess for Unreal, the 64 GB alias region that
  [Master Detective Archives: RAIN CODE](../0100149019460000/README.md) (the same engine generation) plays with. `sys_resource` and
  `address_space` are what the NPDM declares.
- The app's footprint peaked at 2.8 GiB in the session and had levelled off by its end. Whether it reached the Version 2 expansion was
  not noted.
- The rewriter matched `FMallocBinned3`, Unreal's engine region, and the SDK's node area and region alignment cuts in this build.

## Frame rate

- About 60 fps with no patch: the game sets a present interval of 1 itself, although `rhi.SyncInterval` is 2 in its device profile. The
  session averaged 59.6 fps, 1 % low 40 fps, with the app's cap at 60. The game's speed was not measured against a clock.
- Hitches: after the first minute 527 frames took more than 33.4 ms, not counting a return from the background, 169 of them more than
  50 ms. 159 moved memory pools (5 ms or more; the longest frame, 1.8 s, was the first area load), 3 waited for new pipelines, and 327 name
  no clear cause, mostly 33 to 50 ms. They came more often later on: 14 a minute in the first 13 minutes, 25 a minute after. The log also
  has the phone at thermal status 1 for most of the session, with its CPU clocks capped, and the GPU busier in the second half.
- It was a first run, with no pipeline cache: 4,130 draws were skipped while their pipelines were made in the background (longest wait
  344 ms). A start with the cache was not compared.

## Add-on content

Eleven add-ons, indices 1 to 10 and 14, each with containers of its own. Add-on 1 is the Version 2 expansion (`pakchunk2`, 6.1 GB); the
others are 2.5 MB or less.

## English translation

The fan translation "English Translation" v0.3.1 for 2.0.1 is a files mod; this kit holds nothing of it. The device session
ran with it, but whether the text shows in English was not noted. Checked on a PC:

- Its files are whole: every entry of its two version 3 paks has the SHA-1 its index names. They replace the game's own files: 783
  dialogue files, 35 movies, 337 of the 353 container chunks.
- It brings no shaders. With it laid over the RomFS, the targeted split gives this kit's tables byte for byte, and prints two `[RED]` lines
  that a version 3 pak's footer is not read. They stop nothing.

## Open

- Qualcomm's own driver, and any other device.
- A second start, to see which hitches stay with the pipeline cache, and loading a save after a restart.
- The Version 2 expansion in play, with its add-on's shaders read (Shaders, above).
- The `.pnk` itself, imported and built on a phone.
- No smoke route (`smoke.tsv`) yet.
