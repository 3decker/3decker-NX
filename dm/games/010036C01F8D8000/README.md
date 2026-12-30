# Angel at Dusk (`010036C01F8D8000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/a539a1a0/dm/games/010036C01F8D8000) (a539a1a0, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: about 31 minutes of play, 60 fps.
>
> - Only the update 2.08 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.

Switch release 2.08 (base `v0` + update `v131072`), DxLib, Nintendo SDK 18.3.2, NVN. The [profile](game.tsv) loads `main`, `subsdk0` (`GLSLC`), `subsdk1` (`NintendoSDK_movie`) and `sdk`.

On the Mac: verified through menus and ~31.7 minutes of gameplay in a packed standalone `.app` at 60 fps with audio, zero `UNIMPL` calls, and zero crashes. Not tested on iPhone or iPad yet.

## What it needs

The provisional profile's memory and rendering defaults held. No host change, game-specific rewriter cut, or SDK cut was needed.

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 subsdk1 sdk` | [`game.tsv`](game.tsv) | `subsdk0` provides GLSLC for the game's runtime-compiled shaders; `subsdk1` provides `NintendoSDK_movie` |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource, so `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | standard 4 GiB layout with a 3,285 MiB application pool |
| `shader_groups /glslc_capture/=runtime` | `game.tsv` | all shaders come from the runtime GLSLC capture |

## Shaders

`main` embeds 5 GLSL sources (DxLib) and calls `glslcCompile` in `subsdk0`; RomFS holds no static BNSH or BAHS shader files. `scripts/build_ipa_from_nsp.py` runs the standard [runtime GLSLC capture](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc) during boot.

The boot capture produces 23 single-stage outputs (7 vertex, 16 pixel). One additional shader (`f94e5068f0945adf`) compiles later during gameplay and is captured with `DM_GLSLC_CAPTURE` (24 total, passed via `--glslc-play`). All 24 translate and build to Mac Metal libraries (`shader chain 09b9353d4d06`, Xcode 27.3 / Apple Metal 32023.928) with zero failures.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `Angel at Dusk.app` directly; logs go to `~/Library/Logs/nxnative/010036C01F8D8000.log` and saves/settings to `~/Library/Application Support/nxnative/010036C01F8D8000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-18**, Apple M1, macOS 26.6.2 (25G83), Xcode 27.3 (27C47), standalone Mac app (`DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~31.7 minutes (114,000+ frames) at 60.0 fps (`on-screen p99 16.67 ms` in steady windows, 317/365 × 300-frame windows with 0 drops; `GPU p50 2.29 ms` median, `CPU 18%` median).
  - Game enqueue-to-screen latency: `p50 27.7–32.6 ms` (median `30.8 ms`), `p95 31.7 ms` median (`DM_PRESENT_DEPTH 1`).
  - Audio: SDK 16-layout renderer at 48 kHz, 240 samples/frame (`audren` mean `0.01 ms`); 0 underruns across 380,000 device callbacks.
  - Memory: stable around `1,404–1,532 MiB` resident (`558–684 MB` GPU allocated) in steady gameplay, no unbounded growth.
  - One late-compiled shader (`f94e5068f0945adf`) was captured during playtest and folded into the final `.app` build (24/24 shaders). Zero `UNIMPL`, zero crashes, clean exit (`0`), 10 pipeline bases saved.

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only update `v131072` (2.08) was tested.
