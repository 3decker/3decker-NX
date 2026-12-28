# Harvest Moon: The Winds of Anthos

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #172](https://github.com/davdxpx/peanuts-kits/pull/172) (a3b333b6, by Filip722; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor (Snapdragon 8 Gen 2), Turnip 27.0.0-R2: ten minutes of farming, 60 fps; with Qualcomm's driver, up to the tutorial.
>
> - Only the update 1.4.3 (`v458752`) is accepted.

This experimental kit covers 1.4.3 (v458752) on Android. The full map has 134,982 shader entries. The targeted scan reproduced the map, facts, shader pairs and pipeline pairs byte for byte.

## Prepare

The original build stopped at `main+0x443b18` while rewriting a Unity IL2CPP method call. The Thor run used a local rewriter change. The [shared rewriter PR](https://github.com/igawa6/peanuts-native/pull/2495) handles a similar call in Moving Out 2. Verify this build against it before release.

## Device results

On AYN Thor with Turnip 27.0.0-R2, the player reached Lectenbury Village, tilled, planted and watered all nine plots, then explored the fields during the chicken quest. Six active sections totalled 613.7 seconds at the game's 60 fps setting. Peak PSS was 3,623 MiB. The alias mapping reached 7.26 GiB of the 7.375 GiB reserved for it. Larger areas may need more room.

The system driver reached the tilling tutorial. Both runs used the local profile. Check Prepare from the installed kit, saving and reloading, and later areas before release.

[Shader map discussion](https://github.com/igawa6/peanuts-native/issues/1754)
