# Metal Slug Tactics (`0100BE6015772000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100BE6015772000) (07f4acc4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: 11 minutes.
>
> - Only the update 1.0.4 (`v262144`) is accepted.

Build kit for **Metal Slug Tactics** (`1.0.4` / `v262144`, Unity `2022.3.29f1` IL2CPP + NVN, FMOD audio, `NintendoSDK_movie`, Nintendo SDK `17.5.8`).

## Builds

- `1.0.4` (`v262144`): `main` `61f64bfa56b20b8b7bb5870561b59fee`, `sdk` `71b1a025aa30641a53aa4fc53ca742a6`, `subsdk0` `29b829cc3bb8021bbd447c98f71a66f2`

## Profile notes

- Standard Unity 2022.3 IL2CPP + NVN profile (`modules`: `main subsdk0 sdk`, `address_space`: `39`, `sys_resource`: `0x1000000`).
- `depth_mode zero` matches the game's `near = 0` depth range so Launch-1 shader parts align from frame 1.
- 3,100 shaders (40 compute, 4 geometry, 1,530 pixel, 1,526 vertex) across 8 RomFS files and `main`; 100% validate under `spirv-val --target-env vulkan1.3`.

## Device run

- **Device:** AYN Thor (Snapdragon 8 Gen 2 / Adreno 740, 16 GB RAM, Android 13)
- **App:** Local Devnuts bring-up build (`dev.nxnative.android.devnuts`, `0.1-bringup`, upstream `dev` `3086b5186177`, `.pnk` loaded via **Use a kit file…**)
- **Driver:** `Turnip_A6xx_A7xx_P1-Fix` (`Mesa 27.0.0-devel git-2648b2059f`, Vulkan `1.4.367`)
- **Duration:** `685.3 s` (`11.42 min`) cumulative across `137` pace windows (frame `40,258` at `686.6 s`, final frame `40,320`), `10.25 min` (`615.0 s`) active gameplay across `123` active 5.0 s windows
- **Performance (60 fps cap):** `59.8 fps` median (`50.8–61.2 fps` across 46 `fps:` readings; `59.7 fps` median across 5.0 s pace windows), median of 300-frame window `p50` `16.71 ms` (`16.48–16.92 ms`), median of window `p95` `21.23 ms` (`17.69–25.86 ms`), whole-run median GPU busy `p50` `5.80 ms` (`6.00 ms` active). Worst active/load frame `2,774.4 ms` on initial load (`11.3 s`); worst frame overall `3,185.6 ms` on background/resume (`686.6 s`).
- **Memory & thermals:** peak footprint `2,162 MiB`, peak GPU memory `1,424 MiB`, thermal `0/0/0`.
- **Stability:** `0` `[RED]` errors, `127` graphics + `40` compute pipelines (`0` failed, cold cache), `2` startup audio underruns (`35.0 ms` in callbacks `0–2000`, `0` across remaining `72,000` callbacks), `5` atomic save commits verified.
