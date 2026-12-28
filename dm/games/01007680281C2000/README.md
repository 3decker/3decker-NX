# Touhou Koumakyou: New Classic - the Embodiment of Scarlet Devil (`01007680281C2000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/6bff0afa/dm/games/01007680281C2000) (6bff0afa, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.08 (`v393216`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch update 1.08 (`v393216`), native C++ engine with runtime GLSLC shaders, Nintendo SDK 22.2.0, NVN (`dm/gfx/nvn/nvn_mtl.m`). The [profile](game.tsv) loads `main`, `subsdk0` (GLSLC), and `sdk`.

On the Mac: verified through menus and gameplay in a packed standalone `.app` at 60 fps with audio, prewarmed pipeline archive, zero `[RED]` lines, and zero missing shaders. Not tested on iPhone or iPad yet.

## What it needs

The provisional profile's memory and rendering defaults held. No host change, game-specific rewriter cut, or SDK cut was needed.

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | [`game.tsv`](game.tsv) | `subsdk0` provides the Switch GLSLC compiler alongside `main` and `sdk` |
| `shader_groups /data/=data` | `game.tsv` | matches the provisional profile's group layout for the captured runtime shaders |
| [`pso_manifest.tsv.gz`](https://github.com/seedds/nxnative/blob/6bff0afa/dm/games/01007680281C2000/pso_manifest.tsv.gz) | profile | prewarm seed list (28 render pipeline rows from inbox 1.03 captures; 9 unique pipelines compiled into the Mac archive, 0 compiled at runtime during gameplay) |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource, so `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | standard 4 GiB layout with a 3,285 MiB application pool |

## Shaders

Runtime-compiled NVN shaders via GLSLC (`subsdk0`): `main` holds 4 GLSL sources and calls `glslcCompile` at boot. `scripts/build_ipa_from_nsp.py` captures 27 shaders on the Mac (10 vertex, 17 pixel; identical hashes to 1.03) and translates all 27 cleanly through `dmsh_build.py` with zero failures and zero late-compiled or missing shaders during gameplay.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `Touhou Koumakyou - New Classic - the Embodiment of Scarlet Devil.app` directly; logs go to `~/Library/Logs/nxnative/01007680281C2000.log` and saves/settings to `~/Library/Application Support/nxnative/01007680281C2000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-21**, Apple silicon Mac, standalone Mac app (`1.0 GB`, update `1.08` / `v393216`, `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~2 minutes (`7,200+` frames) at locked 60 fps (`p50 16.66–16.68 ms`, `NVN submit+present p50 0.07–0.68 ms`, `GPU p50 1.82–2.62 ms`).
  - Game enqueue-to-screen latency: `p50 30.5–31.7 ms`, `p95 31.2–32.6 ms`, `0` acquire timeouts.
  - Prewarm archive (`applegpu_g13g`, `257.6 KB`): `28` pipelines indexed in `10.8 ms`, `0` bases compiled at runtime, `0` unmapped shaders.
  - Memory: `640–648 MB` resident (`245–254 MB` GPU allocated), `0` memory-pressure warnings.
  - Audio: `24,000` device callbacks, `0` underruns (`0.0 ms` zero-padded).
  - Zero `[RED]` lines, zero `UNIMPL`, zero missing shaders (`27/27` translated), zero crashes.

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only update `v393216` (1.08) was tested with this profile.
