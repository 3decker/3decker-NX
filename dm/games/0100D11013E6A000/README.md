# ESCHATOS (`0100D11013E6A000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/531d7a42/dm/games/0100D11013E6A000) (531d7a42, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the game boots and runs.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch base release 1.0.0 (`v0`) uses Nintendo SDK 11.4.0, NVN (50 static shader stages across 27 `.bnsh` files in `nx/shader/`) and NintendoWare Atk. The [profile](game.tsv) loads `main` and `sdk`.

## What it needs

- **Conventional heap layout (`sys_resource 0x0`)**: the NPDM declares 0 MB of system resource (`IsVirtualAddressMemoryEnabled` is false), and `main` allocates its heap within the standard 4 GiB reserve (`mem_reserve 0x100000000`, `app_pool 0xCD500000`).
- **Static NVN shaders**: all 50 stages (25 vertex, 25 pixel; 27 variation pairs) live in `nx/shader/*.bnsh` and translate offline with no runtime GLSLC compilation or manual shader facts required.
- **No per-build patches**: the game boots and runs with no rewriter cuts or host workarounds.

## Mac controls

Run `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac-app` and open `ESCHATOS.app`. Standard controller or keyboard bindings work out of the box; for low input latency on a fixed 60 Hz Mac display, set `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and `DM_FULLSCREEN=1` in `~/Library/Application Support/nxnative/0100D11013E6A000/env.txt`.

## Mac validation

- On 2026-12-18 on an Apple M1 (8 GB) with Apple Metal 32023.928 and shader chain `59840de35a4d`, all 50 shader stages (25 vertex, 25 pixel) built with 0 failures and 0 unresolved bindings, producing a 2.2 MB `applegpu_g13g` pipeline archive and a 685.3 MB standalone `ESCHATOS.app`.
- A Mac playtest run (900+ frames logged in `~/Library/Logs/nxnative/0100D11013E6A000.log` with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, `DM_FULLSCREEN=1`) held 60 fps (`frame time p50 16.68 / p95 16.69 ms`, `GPU p50 3.24 / p95 3.42 ms`, `NVN submit+present p50 0.11 / p95 0.12 ms`, 0 dropped frames after boot, enqueue-to-screen `p50 35.8 / p95 37.9 ms`), logged 432 MB resident / 266 MB GPU allocated, 0 `[RED]` lines, and 0 audio underruns across 2,000 callbacks. Note: the game switches its own present interval `1 → 0` at `main+0xa29cc`.

iOS packaging and physical iOS testing remain unverified.
