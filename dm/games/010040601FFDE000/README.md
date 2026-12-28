# MySims

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #407](https://github.com/davdxpx/peanuts-kits/pull/407) (f46f7dfc, by hasanqazi; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Pixel 8: builds and validates the shaders.
>
> - Only the update 1.4.643285f (`v327680`) is accepted.

This kit covers MySims in Cozy Bundle (010040601FFDE000). MySims Kingdom is a
separate game. Use the base and update together for 1.4.643285f. The original
base is 1.0.0.

## Graphics and controls

The game's NVN shaders are in GameData_NX/Shaders. The updated version has 77 distinct
vertex and pixel pairs and the base has 66. The combined table has 86 pairs. Only the
keys unique to one version appear in shader_optional.tsv.

Handheld mode is the default. The right stick retains its pointer function and the
player can switch to docked mode. The kit uses the app's standard controller support.
It has no custom companion, executable patches, driver overrides or prewarm data.

## Testing

On 2026-12-27 the Pixel 8 built 1.4.643285f from the local kit in 2 min 32 s with
Peanuts Native 0.2.3 on Android 17. The phone translated all 154 shaders and validated
156 SPIR-V modules. The build warned about possible runtime GLSLC sources. The Android
session reported no missing shaders through the first conversation in Town Hall.

With PanVK r11, the opening movie played at about 30 FPS and Town Hall ran near 60 FPS.
Touch selection, virtual sticks, the A button and Android text entry worked. The log
reported eight unbound texture warnings for casFaceShiny at bindings 258 and 259.
There was no obvious visual failure during this test.

Both builds passed separate full and targeted shader scans with matching output tables.
The base-only version, save reload, later gameplay, physical controls and AYN Thor
hardware still need testing. See tests.toml for the Pixel 8 report.
