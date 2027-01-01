# Dragon Quest Builders 2 (Hong Kong release)

> **3decker-NX:** profile from [gabrie's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/9ef98bbe/games/01001C500E72E000) (9ef98bbe, by gabrie; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update 1.7.3 (`v262144`) is accepted.

`01001C500E72E000`, game version 1.7.3 (update v262144). Brought up 2026-12-22 for Peanuts 0.2.2.11; neither this release nor the western one (`010042000A986000`) had a profile upstream.

- Provisional profile generated from the survey (`scripts/build_ipa_from_nsp.py`, `profile_guess.py`), then the shader split was run by hand as NEW-GAME.md requires.
- First device run was a black screen: 6 runtime GLSLC shaders were missing from the shader library (`[RED] shader ... not in library`, 0 draws). They were captured on device with `DM_GLSLC_CAPTURE`, the split re-run (2101 -> 2107 shaders), and the pack and APK rebuilt. The profile's `shader_groups` carries the `/glslc_capture/=runtime` group for them.
- Verified on Retroid Pocket Duo Lite Plus (Turnip Duo v5.1, docked 1080p): the game boots past its loading screen into the opening 3D scene, 671 draws at 36 fps, no `[RED]` lines; the dual-screen companion displays fullscreen on the second screen with live data. The system driver, long sessions, saves and later scenes were not separately verified.
- No companion is bundled in the APK, as upstream: the player installs the companion `.dsmod.zip` separately.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 830), app 1.9.3. The longest run is of 1 minute. #3034.
- No report of a problem.
