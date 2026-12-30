# PSYVARIAR DELTA (`0100EC100A790000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/c22416c4/dm/games/0100EC100A790000) (c22416c4, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening movie, the menus and play, 60 fps.
>
> - Only the update 1.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.3 (`v196608`, JP; with Blanche DLC `0100EC100A791001` licence-only AOC), Unity IL2CPP, FMOD, Nintendo SDK 4.4.0, NVN (`dm/gfx/nvn/nvn_mtl.m`). The [profile](game.tsv) loads `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

On the Mac: verified through the opening movie, menus, and gameplay in a packed standalone `.app` at 60 fps with audio, Blanche DLC mounted, zero `[RED]` lines, and zero missing shaders. Not tested on iPhone or iPad yet.

## What it needs

The provisional profile's memory and rendering defaults held. No host change, game-specific rewriter cut, or SDK cut was needed.

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | [`game.tsv`](game.tsv) | `subsdk0` provides `NintendoSDK_movie` alongside `main` and `sdk` |
| `depth_mode zero` | `game.tsv` | Unity uses D3D/Metal `near=0` depth mode; setting it lets the prewarm pipeline archive match at runtime |
| `shader_groups /Data/=data` | `game.tsv` | groups UnityFS and `.assets` NVN shaders extracted from RomFS `/Data/` |
| [`pso_manifest.tsv.gz`](https://github.com/seedds/nxnative/blob/c22416c4/dm/games/0100EC100A790000/pso_manifest.tsv.gz) | profile | prewarm seed list (54 pipelines captured from Mac boot + playtest) |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource, so `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | standard 4 GiB layout with a 3,285 MiB application pool |

## Shaders

Static NVN shaders only (no runtime GLSLC/OpenGL shader compilation): `shader_split.py` extracts 855 shaders (12 compute, 402 pixel, 441 vertex — 851 from `/Data/` and 4 from `main`). All 855 translate cleanly through `dmsh_build.py` with zero failures and zero missing shaders at boot.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `PSYVARIAR DELTA.app` directly; logs go to `~/Library/Logs/nxnative/0100EC100A790000.log` and saves/settings to `~/Library/Application Support/nxnative/0100EC100A790000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-19**, Apple M1, macOS 26.6.2 (25G83), Xcode 27.3 (27C47), standalone Mac app (`567.1 MB`, `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~3.8 minutes (`13,643+` frames across 36 × 300-frame windows) at 60 fps; steady-state gameplay (`frames 3,600–13,500`) had only `9` single-frame drops, coinciding with first-time pipeline compiles (all 54 captured pipelines are now folded into `pso_manifest.tsv.gz`).
  - Game enqueue-to-screen latency: `p50 31.1–31.7 ms` (median `31.4 ms`), `p95 31.9–32.3 ms` (median `32.2 ms`) in steady gameplay (`DM_PRESENT_DEPTH 1`).
  - Memory: steady `1,385–1,452 MB` resident (`934–994 MB` GPU allocated), `0` memory-pressure warnings.
  - Audio: `1` underrun total across `44,000+` device callbacks (`0` underruns across the final 25 windows).
  - Opening `1920×1080` AVC 30 fps movie decoded via VideoToolbox; Blanche DLC (`aoc: 1.img`) mounted cleanly.
  - Zero `[RED]` lines, zero `UNIMPL`, zero missing shaders (`855/855` translated), zero crashes, clean exit (`0`).

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only update `v196608` (1.3) was tested.
