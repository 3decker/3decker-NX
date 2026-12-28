# STAR WARS™: Battlefront Classic Collection

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #460](https://github.com/davdxpx/peanuts-kits/pull/460) (3147c02f, by Dooode; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip 27.0.0-R2: 8 minutes of the first game at 60 fps and 20 of the second, between 41 and 60 fps.
>
> - Only the update 1.0.4 (`v262144`) is accepted.

Update 1.0.4 (`v262144`) of the Switch release: both games in one program. `main` is a small start program that loads `nro/SDL.nro` and then `nro/Battlefront1.nro` or `nro/Battlefront2.nro`. SDK 16.2.0. It draws with Vulkan, not NVN.

## Status

Both games play on one device, in a build of the app with this profile inside. The kit needs two changes in the app that 0.2.3 does not have:

- [peanuts-native #4010](https://github.com/igawa6/peanuts-native/pull/4010): the app reads the `guest_vulkan` row of a kit. It is in `dev` and comes with 0.3.0; `kit.toml` asks for it as `kit.guest_vulkan`.
- `optimalBufferCopyRowPitchAlignment` has to be 1 for the game. Turnip says 128, and then every picture the game loads is sheared. That is [peanuts-native #4105](https://github.com/igawa6/peanuts-native/issues/4105), still open. It has no feature name yet, so `kit.toml` cannot ask for it.

## Tested on

- AYN Thor Max (Snapdragon 8 Gen 2, 16 GB, Android 13), Turnip 27.0.0-R2, 2026-12-26, in a build of `v0.2.3-1` with this profile in `games/` and the limit set to 1. Not from the `.pnk`.
- Battlefront I: 8 minutes in one run. Median frame time 16.6 ms, 95 % within 18.6 ms. No error line in the log.
- Battlefront II: 20 minutes in one run. 55.9 fps on average, the slowest 1 % at 30 fps, median frame time 16.6 ms, 95 % within 31.4 ms. It dips to between 41 and 45 fps at worst, with the chip at 51 °C. No error line in the log.
- In the picker, left, right and A do nothing until up or down was pressed once. The game's own code does that.

## Builds

| Version | Display | `main` | `sdk` |
|---|---|---|---|
| `v262144` | 1.0.4 | `b4aa53d6b0d7b359e361485466f36454` | `3053b22935e32ddf15ef81997603e5c2` |

The base game without the update was not tried and has no `build` row.

## Shaders

No NVN shaders. The game brings 3,933 SPIR-V modules, 2,464 in `data1/_lvl_switch/core.lvl` and 1,469 in `data2/_lvl_switch/core.lvl`, and compiles its pipelines from them. They go to the phone's driver as they are.

## Memory

`sys_resource` and `address_space` are what the NPDM declares. `mem_reserve` and `mem_alias` are guesses that work: `main` asks for a heap of 3 GB.

## Open

- A run from the `.pnk`, once an app has both changes. A run on the device's own driver.
- Why Battlefront II dips below 60.
- `smoke.tsv` is not written yet.
- Whether the game's speed follows the frame rate. Until then the limit is 60.
- Online play is out of scope.
