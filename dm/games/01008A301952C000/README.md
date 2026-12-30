# Cosmo Dreamer (`01008A301952C000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/6a900198/dm/games/01008A301952C000) (6a900198, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and play, 60 fps.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.

Switch release 1.0.1 (`v65536`, base `v0` + update `v65536`), DXLib, Nintendo SDK 14.3.0, NVN. The [profile](game.tsv) loads `main`, `subsdk0` (`GLSLC`), `subsdk1` (`NintendoSDK_movie`) and `sdk`.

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

The boot capture produces 22 single-stage outputs (7 vertex, 15 pixel). All 22 translate and build to Mac Metal libraries (`shader chain 59840de35a4d`, Xcode 27.3 / Apple Metal 32023.928) with zero failures and zero missing shaders.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `Cosmo Dreamer.app` directly; logs go to `~/Library/Logs/nxnative/01008A301952C000.log` and saves/settings to `~/Library/Application Support/nxnative/01008A301952C000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-18**, Apple M1, macOS 26.6.2 (25G83), Xcode 27.3 (27C47), standalone Mac app (`483.0 MB`, `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~5 minutes (18,000+ frames) at 60.0 fps (`on-screen p99 16.67 ms`, 36 dropped frames across 60 × 300-frame windows, 55/60 windows with 0 drops; `GPU p50` median `1.78 ms`, `CPU` median `11%`).
  - Game enqueue-to-screen latency: `p50 28.7–32.1 ms` (median `31.2 ms`), `p95` median `32.1 ms` (max `32.8 ms`), `DM_PRESENT_DEPTH 1`.
  - Audio: SDK 14 renderer at 48 kHz, 240 samples/frame (`audren` mean `0.01–0.02 ms` / max `0.09 ms`); 0 underruns across 60,000 callbacks.
  - Memory: stable at `2,751–2,978 MB` resident (`2,027–2,238 MB` GPU allocated), no growth.
  - Zero `[RED]` lines, zero `UNIMPL`, zero missing shaders, zero crashes, clean exit (`0`), 6 render pipelines prewarmed from archive in `0.9 ms`.

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only update `v65536` (1.0.1) was tested.
