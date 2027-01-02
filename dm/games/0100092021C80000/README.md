# Tomb Raider: Definitive Edition (`0100092021C80000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100092021C80000) (a9585071, by delusional-png; GPL-3.0-only). **Most reports say it closes (1 that it works, 5 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: OnePlus Pad 2 (Adreno 750): 34 minutes with Turnip 27.0.0-R2 and 31 with Qualcomm's driver, 30 fps.
>
> - Only the update 1.0.1 (`v65536`) is accepted.

> **3decker-NX, 2026-12-27:** also takes 1.0.4 (`v262144`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run by us. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.0.1 stays as it is.

Update `1.0.1` (`v65536`), SDK 19. Crystal Dynamics Foundation engine on NVN, with TAFS v3 / DRM v22 / CDRM `.tiger` archives (`Priority0.000.tiger` to `Priority0.004.tiger`) and NROs (`nro/kitt-Switch-shipping.nro`, `nro/kitt_support-Switch-shipping.nro`).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.0. The longest run is of 10 minutes. #6172.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 5 reports**: 5 that it closed or got stuck. 1 device model sent only problems.

## Status

Playable on Android (OnePlus Pad 2, Adreno 750, 12 GB RAM, Android 16) on both Turnip and the Qualcomm system driver. `push_desc_qcom_old off` avoids descriptor crashes on Qualcomm drivers before `512.800`.

## Tested on

- OnePlus Pad 2 (Adreno 750, 12 GB RAM, Android 16), `peanuts-native-0.2.1-dev` (`57b2617f25d1`), profile defaults only:
  - Turnip `27.0.0-R2` (`Vulkan 1.4.367`): 34.2 min (`61,665` frames), 30.0 fps median (min 15.6 / max 30.5), peak Android PSS 2,137 MB (flat ~2,044-2,137 MB), peak guest footprint 2,106 MiB, 0 audio underruns / 546,000 callbacks, 58 save commits, no crashes or Vulkan errors.
  - Qualcomm system driver (`762.41` / `0x802fa029`): 30.9 min (`55,800` frames), 30.0 fps median (29.9 avg, min 15.5 / max 30.1), peak Android PSS 1,129 MB (flat ~1,032-1,129 MB), peak guest footprint 1,187 MiB, 0 audio underruns / 494,000 callbacks, 27 save commits, no crashes (one benign `[RED]` `vk: texture copy 0x35 -> 0x35 needs a draw (VkFormat 129)`).
  - `scripts/device_smoke.py` (`ABBA`, 90 s per run, Turnip `27.0.0-R2`): PASS (`2/2 -> 2/2`, 29.96 -> 29.975 fps, p95 33.905 -> 33.87 ms, 0 missing shaders, no new `[RED]` kinds).

## Builds

- `v65536` (`1.0.1`): `main=2a4a71e176daa3566d7551d8165473c7`, `subsdk1=df7a3960c74c3a4803f826c587153252`

## Open

- `app_pool 0xCD500000` is the survey default.
- Base `v0` without `1.0.1` (`v65536`) and iOS/macOS are untested.
