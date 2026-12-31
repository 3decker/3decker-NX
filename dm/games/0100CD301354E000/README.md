# Sam & Max Save the World (`0100CD301354E000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #652](https://github.com/davdxpx/peanuts-kits/pull/652) (43690365, by delusional-png; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus Pad 2 (Adreno 750): 15 minutes with Turnip and under 2 with Qualcomm's driver, 60 fps.
>
> - Only the update 2.2.0 (`v851968`) is accepted.

Update `2.2.0` (`v851968`) over base `1.0.0` (`v0`). Custom Telltale Tool engine (Skunkape Games).

## Shaders

21,430 shaders mapped from `SM1_nx_ShadersPatch01.ttarch2` and `SM1_nx_Shaders_mem.ttarch2` (`#TT2@` offsets), plus 43 compute shader facts.

## Status

Playable at 60 fps on default settings (`SGSR 1`, `60 fps`, all Advanced switches on Auto) on both Turnip and the Qualcomm system driver.

## Tested on

- OnePlus Pad 2 (`Adreno 750`, 12 GB RAM, Android 16), `peanuts-native-0.2.3`:
  - **Turnip `26.0.0-R2`** (`Mesa 26.0.0-devel`, Vulkan `1.4.330`), 60 fps: 15 min (`54,000` frames) past the first scene, steady 60.0 fps, median frame time `16.67 ms`, slowest `82.65 ms`, peak footprint `2,138 MiB`, 0 crashes, 0 failed pipelines, save commits working. One `[RED]` format-view notice on an `800x450` image (`VkFormat 37` viewed as `VkFormat 98`), handled automatically.
  - **Qualcomm system driver** (`512.762.41`, Vulkan `1.3.128`), 60 fps: 1.75 min (`6,300` frames), steady 60.0 fps, median frame time `16.67 ms`, slowest `67.61 ms`, peak footprint `783 MiB`, 0 crashes, 0 `[RED]` lines.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `1.0.0` (`v0`) | `main` | `4fbe0b4d08d5393439d64ac494d0f0c9` |
| `2.2.0` (`v851968`) | `main` | `38c26ff16b0a719e3ab55f0ae4b1e4bb` |
| `2.2.0` (`v851968`) | `sdk` | `d9add76fc264863d85fbbd1d70076c76` |
