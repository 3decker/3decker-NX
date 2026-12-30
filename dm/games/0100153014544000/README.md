# STAR WARS: The Force Unleashed

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100153014544000) (15b56404, by Shimirus; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 13 minutes, to the middle of the first level.
>
> - Only the update 1.0.4 (`v262144`) is accepted.

- Title ID: `0100153014544000`
- Build: update 1.0.4 (v262144) over the base game, SDK 12.3.7, Krome's own engine on NVN
- Shaders: 206 (103 vertex, 103 pixel, in 103 pairs), all from the 19 `.shd` files in `Override_NX.rkv`
- Memory layout, modules and depth mode: read from the game's code modules and `main.npdm`
- Depth mode: `gl`, as `main` never calls `nvnDeviceSetDepthMode`
- Frame rate: the game's own (it asks for present interval 1); the kit sets no limit

## Status

Runs on an AYN Thor Max (Adreno 740, Android 13, Peanuts Native 0.2.3, Turnip v27.0.0-R1), **with the line below**: one run of 13 min 19 s to the middle of the first level, no crash and no fault seen, median 59.2 fps with frame generation on (LSFG x2), saves kept after closing the game and starting it again.

## Peanuts Native 0.2.3 needs a line in Extra environment

Without it the game closes at startup, before the first picture. In the game's settings, under Extra environment:

```
DM_GAME_ARGS_ADD=a a a a a a a a a a a a a a a a a a a a
```

The cause is in the app. The game writes a zero at the end of each of its arguments (`main+0x2d0870`), and the host gives it `argv[0]` as a string literal (`engine/host/main.c`), which is read-only. The line helps because the game ignores its arguments when it gets more than 20 (`main+0x27f4fc`). Reported as igawa6/peanuts-native#4149; the line is no longer needed once `argv[0]` is writable.

## Open

- One `[RED]` line: a copy of the depth image is not handled by the host. From the code it serves the light sources' visibility test, so lens flares may be missing or wrong. None was noticed while playing
- The Qualcomm driver, play without frame generation, and everything after the middle of the first level
- A prewarm seed
