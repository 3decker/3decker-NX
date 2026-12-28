# コットンリブート ハイテンション！ (Cotton Reboot High Tension!)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/8eb27fea/dm/games/010050001F7E4000) (8eb27fea, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.6 (`v393216`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

- Title ID: `010050001F7E4000`
- Build: `v393216` (`1.0.6`, base `v0` + update `v393216`, `main=a0dce4c73588fcab5938adca49e617fb`, `subsdk0=65402c2e03e4b2c1cbec25c038d48d79`, `subsdk1=e2970aa61f198ea32fbb247932d90406`, `sdk=d83a56a5558798414c78ec722867a7da`)
- SDK: `19.3.9` (NVN, `subsdk0` GLSLC, `subsdk1` `NintendoSDK_movie`)
- Engine: custom 2D engine (`BNTX`, `BNSH`), NVN
- Languages: Japanese (`ja`) only

## Status

Verified on Mac (Apple M1, 8 GB RAM):
- Boots cleanly at 60 fps (`p50 16.67 ms`, `p95 16.74–16.75 ms`, `max 16.79 ms` at frame 1800, GPU `p50 0.68–2.60 ms`, submit+present `p50 0.26–0.42 ms`) through the Japanese warning screen, opening movie (`361` video frames avg `3.01 ms`, `287` audio packets avg `0.12 ms`), and `RocketEngine` logo with **0 `[RED]` lines**.
- `6/6` shaders built cleanly (static `BNSH` plus 2 captured runtime GLSLC outputs: `96741075cea77401.glslc` and `f6fc60254c51a263.glslc`), with `0` undecoded bindings, `0` unrecognized binding kinds, `lost without failing: nothing`, lower-left GL origin, and default `near=-w` depth mode.
- Audio renderer runs at 48 kHz with `0.19–0.20 ms` mean render time (5 ms budget).

Remaining validation:
- Full playtest from the title screen through modes and stages, speaker audio check, confirming no late modes invoke `glslcCompile`, and post-playtest log check for enqueue-to-screen latency and dropped frames.

## Profile notes

- No rewriter cuts or host overrides are needed.
- `modules` keeps `main subsdk0 subsdk1 sdk` (`main` calls `glslcCompile` in `subsdk0` and imports `subsdk1`).
- `mem_reserve` is `0xb0000000` (2048 MB heap region, accounting for 1409.4 MB `main` bss).
