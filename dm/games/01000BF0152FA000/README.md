# Zombie Army 4: Dead War (`01000BF0152FA000`)

> **3decker-NX, 2026-12-31:** the frame rate caps and the picture shape of [peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/01000BF0152FA000) 1.1.0 (c690b7f4, CarlosFGms, GPL-3.0-only), not run by us. It starts at 60 fps, with caps up to 120: its author measured 60.1 fps at the right game speed on a Galaxy S24 Ultra (Adreno 750, Turnip 27.0.0-R4); the other caps were not measured. With 1.1.0, Display Fill draws the 3D world at the screen's shape; the HUD still stretches.

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/01000BF0152FA000) (9ff5e0dc, by 𝕏0L0™; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: Galaxy S24 Ultra (Adreno 750): street combat with Turnip 27.0.0-R4 at 30 fps, and about 10 minutes with Qualcomm's driver.
>
> - Only the update 1.1.0 (`v65536`) is accepted.
> - A Turnip driver ran it faster than the system one.

Rebellion's Asura engine (NintendoSDK `13_3_0`, 64-bit).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 4 device models** (Adreno 725, Adreno 735, Adreno 740, Adreno 829), app 2.0.4 to 2.1.0. The longest run is of 10 minutes. #4319, #4586, #5614, #5789, #6470.
- **Problems: 1 report**: 1 of wrong graphics. 1 device model sent only problems.

## Versions

- `v0` (`1.0.0`): `main=da29140beeff4a89b9008918a3b8d957`, `subsdk0=7e9f31f59e001cf5d9b546ffb233f480`, `sdk=2bf3519216f5b9d3e8ce26863c2e98b6`
- `v65536` (`1.1.0`, package): `main=cec15ed08aa674444453adf676027ac7`, `subsdk0=7e9f31f59e001cf5d9b546ffb233f480`, `sdk=2bf3519216f5b9d3e8ce26863c2e98b6`
- 18 DLCs (`01000BF0152FB0C9`–`01000BF0152FB0D1`, `01000BF0152FB12D`–`01000BF0152FB135`)

## Shaders

- `misc/ChunkedLIRAData.asr` (`AsuraZsb` + zstd frame) via `dm/gfx/tools/formats/ssr_asura.py`, plus 2 GLSLC shaders in `main` (6,850 shaders total in `v65536`; 19 `v65536`-only pixel shaders in `shader_optional.tsv`).

## What it needs

- `DM_NVN_CMD_OVERFLOW_HOST=1` (`option` + `recommend` in `game.tsv`, `baseline 2`): the game records its static G-buffer `SetRenderTargets` setup once at load into a small guest command slot and `CALL`s it every frame. Because the host's command records are larger than hardware commands, the slot overflows into the per-frame command ring and gets overwritten, leaving the main geometry pass depth-only (`ncolor=0`) while deferred lighting samples a frozen G-buffer.

## Status

- **Playable** on Samsung Galaxy S24 Ultra (`SM-S928B`, Adreno 750):
  - **Turnip `v27.0.0-R4` (`DM_VK_DRIVER`):** boots and plays through street combat at **30.0–30.1 fps** (`33.2–33.3 ms` frame time) with **0 `[RED]`** or `[YELLOW]` engine errors across 21,900+ frames.
  - **Qualcomm system driver:** tested for ~10 minutes with no graphic glitches (lower frame rate than Turnip).
