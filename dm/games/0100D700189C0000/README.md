# Graze Counter GM (`0100D700189C0000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/0892e90d/dm/games/0100D700189C0000) (0892e90d, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and play, 60 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

Switch update 1.0.2 (`v131072`), GameMaker (`game.win` in RomFS), Nintendo SDK 14.3.0, OpenGL ES 3.2 through EGL (`dm/gfx/gl/hle_gl.m`). The [profile](game.tsv) loads `main`, `subsdk1` (`NintendoSDK_movie`), and `sdk`; `subsdk0` (`NintendoSDK_OpenGL`) is omitted because the host GL layer answers `main`'s EGL imports directly.

On the Mac: verified through menus and gameplay in a packed standalone `.app` at 60 fps with audio, zero `[RED]` lines, zero missing shaders, and zero audio underruns. Not tested on iPhone or iPad yet.

## What it needs

The provisional profile's memory and rendering defaults held. No host change, game-specific rewriter cut, or SDK cut was needed.

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk1 sdk` | [`game.tsv`](game.tsv) | `subsdk0` (`NintendoSDK_OpenGL`) is not loaded; the host GL layer handles EGL/OpenGL ES 3.2, while `subsdk1` provides `NintendoSDK_movie` |
| [`gl_capture.tsv`](https://github.com/seedds/nxnative/blob/0892e90d/dm/games/0100D700189C0000/gl_capture.tsv) | profile | all 50 GLSL stages (25 vertex, 25 fragment) compiled at boot by GameMaker; captured on the Mac via `DM_GL_CAPTURE` and translated offline by `gl_shaders.py` |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource, so `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | standard 4 GiB layout with a 3,285 MiB application pool |

## Shaders

GameMaker compiles its 24 built-in shader variants plus 1 custom shader from `game.win` (`SHDR` chunk count = 1) at boot—50 GLSL stages total (25 vertex, 25 fragment). All 50 are listed in [`gl_capture.tsv`](https://github.com/seedds/nxnative/blob/0892e90d/dm/games/0100D700189C0000/gl_capture.tsv) and translate cleanly into `gl_shaders.metallib` with zero failures and zero missing shaders during gameplay.

## Mac build and run

Pack a standalone Mac app (or pass `--platform mac` for the development host):

```bash
python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac-app
```

Launch `Graze Counter GM.app` directly; logs go to `~/Library/Logs/nxnative/0100D700189C0000.log` and saves/settings to `~/Library/Application Support/nxnative/0100D700189C0000/`. For low-latency play on a fixed 60 Hz display, add `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` to `env.txt`.

## Mac validation

- **2026-12-19**, Apple M1, macOS 26.6.2 (25G83), Xcode 27.3 (27C47), standalone Mac app (`144.4 MB`, `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`):
  - Played for ~8.3 minutes (`30,000+` frames across 100 × 300-frame windows) at 60 fps (`0` dropped frames, `0` longframes, `0` acquire timeouts, 4 pipelines total).
  - Game enqueue-to-screen latency: `p50 28.2–31.3 ms` (median `29.3 ms`), `p95 29.4–32.2 ms` (median `30.8 ms`), `max 60.7 ms` (`DM_PRESENT_DEPTH 1`).
  - Audio: `0` underruns and `0.0 ms` zero-padded across `100,000` device callbacks (240–241 frames each).
  - Zero `[RED]` lines, zero `UNIMPL`, zero missing shaders, zero crashes, clean exit (`0`).

## Open

- iPhone / iPad gameplay, iOS shader builds, and touch controls remain untested.
- Only update `v131072` (1.0.2) was tested.
