# Don't Starve

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100751007ADA000) (07f4acc4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 38 minutes, to the end of the first day, 60 fps.
>
> - Only the update 1.0.10 (`v655360`) is accepted.

- Title ID: `0100751007ADA000`
- Build: 1.0.10 (v655360), SDK 4.5.0, Klei's own engine (Lua scripts, FMOD) on NVN
- Shaders: 86 (34 vertex, 52 pixel), from the 53 `shaders/*.ksh` files; each file is one vertex and one pixel GLSLC output. `main` holds none
- Memory: `main` sets a heap of the pool less the used memory; the NPDM declares no system resource. The rewritten modules take 30 MiB, below the default `mem_used`
- Depth mode: the game never calls `nvnDeviceSetDepthMode`, so the profile keeps the default

## Status

Runs on an AYN Thor Max (Adreno 740, Android 13, Peanuts Native 0.2.3, Turnip v27.0.0-R1): one run of 38 minutes, to the end of the first day, then a short second run. No crash and no fault seen in picture or sound, median 59.8 fps at the 60 cap. The saves were there after closing the game and starting it again; `main` commits a save right after writing it.

The movie `movies/forbidden_knowledge.mp4` is decoded by the hardware decoder.

## Open

- Pauses of 1 to 4 seconds while the game runs (10 in the 38 minutes), several of them right after a save. In play only the one at the end of the first day, during the save, was noticed; the others come from the log. The cause is not known
- The Qualcomm driver, other frame rate caps, and everything after the first day
- The DLC: Hamlet was installed and mounted; whether it plays was not checked
