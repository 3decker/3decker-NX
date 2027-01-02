# BUNNY GARDEN 2

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #683](https://github.com/davdxpx/peanuts-kits/pull/683) (88a60591, by boomerkuigi; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus 13s (Adreno 830), Turnip: 18 minutes at the game's 30 fps.
>
> - Only the base game 1.0.4 (`v0`) is accepted, with no update.
> - It has only been played with a Turnip driver.

Base game `v0` (display 1.0.4), SDK 20.5.19. **Unity 6000.0.61f1** IL2CPP game, published by Qureate, on **NVN** with FMOD.
Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Runs on one phone with Turnip: about 18 minutes at the game's own 30 fps, with no crash. The player reported no problem.

## Builds

| Version | main | sdk | subsdk0 |
|---|---|---|---|
| `v0` (1.0.4) | `284aead26d3090262739d2c34a1b6a39` | `8bfebccd6f5c1392597b364b9ab22a8d` | `b1b31ebc17b9417164a4f5fea049367e` |

## Shaders

37,090 shaders (vertex 17,869, pixel 17,873, hull 543, domain 543, geometry 194, compute 68), 11 of them the player's own in `main`.
`shader_files.tsv` lists the 38 files that hold shaders, of 26,667.

On a PC 37,042 translate, and the 48,170 SPIR-V modules are valid for `spirv-val --target-env vulkan1.3`. The other 48 are pixel shaders of
`Hidden/lilToonRefractionBlur` (48 of its 84) with more than 64 bindings in one stage, over the builder's limit: draws with them would be missing. The phone's build left out the same 48, and the run's log shows no shader that failed to load.

## Memory and frame rate

- **Memory:** the alias region was mapped up to +3.01 GB. The layout is the one of the other Unity 6000.0 games; BALL x PIT has this very `sdk`.
- **Frame rate:** the game asks for present interval 2 and held 30 fps. The kit offers no cap. The kit that was played had `fps_limit 60`, `fps_limit_present 1` and
  `fps_modes 30,60`, and they changed nothing: the log says `present cap 60 fps not applied: this main has neither a frame step nor an engine frame limit`, and
  every 5-second window stayed at interval 2. App 0.2.3 paces by the display only with `present_interval display` or with no `fps_limit`. A display-paced 60 has not been tried.
- **Long frames:** after the first two minutes, 46 over 40 ms and 13 over 100 ms, 3 of them while the app was paused or coming back. The longest other one was 190 ms.
- `pool_giveback async` is taken from Disney Dreamlight Valley, not compared with sync here.

## Tested on

OnePlus 13s (CPH2723, Snapdragon 8 Elite, Adreno 830, 16 GB, Android 17), 2027-01-01, from a `.pnk` in Peanuts Native 0.2.3, Turnip Gen8 patched V41
(driver ID 18). Play time is counted from the frames shown, the title screen included. The game wrote its save. The three frame rate rows were removed after this run.

| Frame rate | Time | Average | 1% low | Stutters | Power | SoC peak | Footprint peak | GPU memory peak |
|---|---|---|---|---|---|---|---|---|
| The game's own 30 | 18 min | 30.1 fps | 25 fps | 12 | 3.1 W | 106 C | 2,999 MiB | 1,229 MiB |

## Open

- A 60 fps option.
- Where the game uses `Hidden/lilToonRefractionBlur`, if it does.
- Loading a save after a restart: not in the log.
- Qualcomm's driver and other devices: not run.
