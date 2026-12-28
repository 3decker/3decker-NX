# COTTON Fantasy

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/83acc3a6/dm/games/0100F67016E1E000) (83acc3a6, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.00 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

- Title ID: `0100F67016E1E000`
- Build: `v0` (`1.00`, `main=26426255f16b5ed66748b88e8f36c7ba`, `subsdk0=ff3407155045cd3aabd068e223862fe4`, `subsdk1=a8cb97803f7f442a3b6cce1c7cd4ee4a`, `sdk=357efc198e728cb5d55265aff304f03c`)
- SDK: `13.3.2` (NVN 55.15, `subsdk0` GLSLC, `subsdk1` `NintendoSDK_movie`)
- Engine: Studio Saizensen's custom engine (`RSON`, `.rxmodel`, `.rxscene`, `.rxanima`, `.rtex`), NVN

## Status

Verified on Mac (Apple M1, 8 GB RAM, packed 2.4 GB `.app` with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
- Playtested for 22,311+ frames (~6 min 17 s, clean exit `0`) through menus, movie playback, and gameplay.
- Steady **60 fps** (`p50 16.65–16.71 ms`, `p95 median 17.34 ms`, GPU `p50 3.22 ms`, range `1.30–4.90 ms`).
- Dropped frames: **53 dropped (6 discarded) / 22,188 frames (0.24%)**; 61 of 74 windows had `0` drops. Spikes were startup/loading transitions (`frame 300`: 16 dropped; `frame 18000`: 15 dropped / 1.04 s stall during a 45.8 MB texture upload; `frame 4200`: 5; `frame 6900`: 4).
- Enqueue-to-screen latency (`DM_PRESENT_DEPTH 1`): **`p50 30.0 ms`** (range `29.2–31.5 ms`), **`p95 30.6 ms`** (max `33.6 ms`, overall peak `73.0 ms`).
- Window origin is lower-left (GL), depth mode stays at the GL default (`near=-w`).
- Audio renderer runs at 48 kHz (0.03–0.04 ms mean render time, 5 ms budget): 3 underruns (5.3 ms zero-padded) in the first 2,000 callbacks at startup, then **0 underruns / 0.0 ms zero-padded** through callback 74,000.
- Movie playback decoded cleanly (`136` audio packets avg `0.11 ms`, `187` video packets avg `2.99 ms`).
- `142/142` shaders (78 pixel, 64 vertex, 86 variation pairs) build cleanly with `0` undecoded bindings, `0` unrecognized binding kinds, `lost without failing: nothing`, `86/86` Metal 4 pipeline bases prebuilt in 1.0 s (`0` failed), and `20` prewarm rows saved in `pso_manifest.tsv.gz`.
- Zero missing/unmapped shaders, zero `glslcCompile` calls, zero crashes, and zero memory pressure warnings (`resident 1783 → 2182 MB`, `GPU 505 → 1627 MB`).

Remaining validation:
- Full clear across later stages/bosses and checking whether any late mode invokes `glslcCompile`.

## Found on this game

- [Precompiled GLSLC outputs in zlib streams in main](https://github.com/seedds/nxnative/blob/83acc3a6/docs/reference/shaders.md#precompiled-glslc-outputs-in-zlib-streams-in-main): `main` links 92 zlib-compressed precompiled GLSLC outputs (`142` unique shaders: `64` vertex, `78` pixel, `86` variation pairs) alongside zlib-compressed GLSL sources; adding `glslc_zlib_streams` to `dm/gfx/tools/shader_split.py` extracts all 142 offline.

## Known messages

- `[RED] NVN unimplemented function called: nvnQueueResetMemoryUsageCounts`: harmless memory-usage statistics reset called by the game during startup (also noted on [0100965017338000](../0100965017338000/README.md)).

## Profile notes

- No rewriter cuts or host overrides are needed.
- `modules` keeps `main subsdk0 subsdk1 sdk` because `main` imports from `subsdk0` (`glslcInitialize`, `glslcCompile`, `glslcFinalize`, `glslcSetAllocator`) and `subsdk1`.
- `zip_store` stores `.membody`, `.memfs`, `.png`, `.rscn`, and `.metallib` uncompressed.
