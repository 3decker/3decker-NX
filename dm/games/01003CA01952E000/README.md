# Like Dreamer (`01003CA01952E000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/3c4bab99/dm/games/01003CA01952E000) (3c4bab99, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and play, 60 fps.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.

Switch base release 1.0.0 (`v0`), DXLib, Nintendo SDK 14.3.0, NVN. The [profile](game.tsv) loads `main`, `subsdk0` (`GLSLC`), `subsdk1` (`NintendoSDK_movie`) and `sdk`.

On the Mac: verified through menus and gameplay in a packed standalone `.app` at 60 fps with audio, zero `[RED]` lines, and zero missing shaders. Not tested on iPhone or iPad yet.

## What it needs

The provisional profile's memory and rendering defaults held. No host change, game-specific rewriter cut, or SDK cut was needed.

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 subsdk1 sdk` | [`game.tsv`](game.tsv) | `subsdk0` provides GLSLC for the game's runtime-compiled shaders; `subsdk1` provides `NintendoSDK_movie` |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource, so `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | standard 4 GiB layout with a 3,285 MiB application pool |
| `shader_groups /glslc_capture/=runtime` | `game.tsv` | all shaders come from the runtime GLSLC boot capture |

## Shaders

`main` embeds 5 LZSS-compressed GLSL sources (DXLib) and calls `glslcCompile` in `subsdk0`; RomFS holds no static BNSH or BAHS shader files. `dm/games/profile_guess.py` detects the compressed embedded GLSL sources and runs the standard [runtime GLSLC capture](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc) during boot.

The boot capture produces 22 single-stage outputs (7 vertex, 15 pixel). All 22 translate and build to Mac Metal libraries (`shader chain d1762643dc76`, Xcode 27.3 / Apple Metal 32023.928) with zero failures and zero missing shaders during gameplay.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `Like Dreamer.app` directly; logs go to `~/Library/Logs/nxnative/01003CA01952E000.log` and saves/settings to `~/Library/Application Support/nxnative/01003CA01952E000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-18**, Apple M1, macOS 26.6.2 (25G83), Xcode 27.3 (27C47), standalone Mac app (`407.2 MB`, `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~6.5 minutes (23,234+ frames) at 60.0 fps (`on-screen p99 16.67 ms`, 26 dropped frames across 77 × 300-frame windows, 72/77 windows with 0 drops; `GPU p50 1.2–1.4 ms`, `CPU 13%`).
  - Game enqueue-to-screen latency: `p50 31.1–32.0 ms` (median `31.6 ms`), `p95 ~32.3 ms`, `max 32.5 ms` (`DM_PRESENT_DEPTH 1`).
  - Audio: SDK 14 renderer at 48 kHz, 240 samples/frame (`audren` mean `0.02 ms` / max `0.07 ms`); 3 underruns total across 78,000 callbacks, 0 underruns in steady gameplay.
  - Memory: stable around `4,396–4,446 MiB` resident (`3,159 MB` GPU allocated), no growth.
  - Zero `[RED]` lines, zero `UNIMPL`, zero crashes, clean exit (`0`), 5 pipeline bases saved to the pipeline archive on exit.

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only base `v0` (1.0.0) was tested.
