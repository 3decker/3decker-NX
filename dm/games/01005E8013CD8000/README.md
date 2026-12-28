# Cotton Reboot!

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/aef47178/dm/games/01005E8013CD8000) (aef47178, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

- Title ID: `01005E8013CD8000`
- Build: `v131072` (`1.0.2`, base `v0` + update `v131072`, `main=8058222ef53ea3d55b74f0bb132b19b8`, `subsdk0=849ce886b48d74b142c42c11a0176c00`, `subsdk1=9fafcfc111ed558a5234bd724befef48`, `sdk=0617f669301f922a811886048dd7b41a`)
- SDK: `10.8.2` (NVN, `subsdk0` GLSLC, `subsdk1` `NintendoSDK_movie`)
- Engine: custom 2D engine (`BNTX`, `BNSH`), NVN

## Status

Verified on Mac (Apple M1, 8 GB RAM):
- Boots cleanly at 60 fps (`p50 16.66–16.68 ms`, GPU `p50 0.38–0.52 ms`, submit+present `p50 0.20–0.41 ms`) through the warning screen, opening movie (`361` video frames avg `2.17 ms`, `288` audio packets avg `0.06 ms`), SUCCESS logo, and `Ver 1.02` title screen (`PUSH A BUTTON`) with **0 `[RED]` lines**.
- `6/6` shaders built cleanly (static `BNSH` plus 2 captured runtime GLSLC outputs: `ed64feb02682e10c.glslc` and `5130140062392adc.glslc`), with `0` undecoded bindings, `0` unrecognized binding kinds, `lost without failing: nothing`, lower-left GL origin, and default `near=-w` depth mode.
- Audio renderer runs at 48 kHz with `0.07–0.15 ms` mean render time (5 ms budget).

Remaining validation:
- Full playtest across Arrange/X68000/Time Attack modes and stages, speaker audio check, confirming no late modes invoke `glslcCompile`, and post-playtest log check for enqueue-to-screen latency and dropped frames.

## Profile notes

- No rewriter cuts or host overrides are needed.
- `modules` keeps `main subsdk0 subsdk1 sdk` (`main` calls `glslcCompile` in `subsdk0` and imports `subsdk1`).
- `mem_reserve` is `0xf0000000` (3072 MB heap region, accounting for 157 MB `main` bss).
