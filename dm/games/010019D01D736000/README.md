# ROMANCE OF THE THREE KINGDOMS 8 REMAKE (Asia) (`010019D01D736000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/010019D01D736000) (a4b58d91, by isairz; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Retroid Pocket 6 (Adreno 740), Qualcomm 676.53 and Turnip 26.0.0 R8: 21 minutes of the April to June 195 scenario, 30 fps; short tests at 60.
>
> - Only the update 1.1.3 (`v851968`) is accepted.
> - It has a 60 fps option, experimental and off at first.

## Status

Reached player control on Android 13 on a Retroid Pocket 6 (Adreno 740, 12 GB). Only update 1.1.3 (v851968), program 0, is profiled. No DLC was included in the local build.

## Builds

The game uses KTGL, NVN and SDK 17.5.3. The SDK and movie module match the [other regional release](../0100C2A01A730000/README.md). The main build differs. The Asian shader split found the same shader keys and pairs, but all 149 locations in main differ. The remaining 59,214 shaders come from RDB archives. The pipeline manifest and binding requests come from the other kit.

## Local verification

The macOS packer rewrote main, subsdk0 and sdk and built a 2,147.1 MiB Android pack. All 59,363 shaders translated. All 89,598 SPIR-V modules, including variants, passed spirv-val for Vulkan 1.3. The packed library matched the validated library byte for byte.

On macOS the full scan of 417 files took 10.72 s. A targeted scan of the three files with shaders took 8.24 s. Both produced byte-identical shader maps, shader facts, shader pairs and pipeline pairs.

## Tested on

Peanuts Native 0.2.3-dev (3086b51) with the bundled profile and desktop pack, separate empty saves and fresh caches. Both runs used Korean and the default frame rate. In the April 195 scenario as Cao Cao, the player selected Xiaopei for espionage, sent an officer and opened the city report. Turnip also reached domestic orders.

| Driver | Session average | 1% low | Median of frame time medians | Worst frame | Peak footprint |
|---|---:|---:|---:|---:|---:|
| Qualcomm 676.53 | 29.8 fps | 24 fps | 33.39 ms | 1355.87 ms | 1697 MiB |
| Turnip 26.0.0 R8 | 29.7 fps | 24 fps | 33.38 ms | 1105.42 ms | 2571 MiB |

Session figures include startup, movies and menus. Each run included about two minutes after reaching the council. Both were stopped from the test app. These were short functional checks with screen recording, not a sustained performance comparison.

### Android smoke test

The included route starts with an empty save. On the RP6 with Turnip R8 and the bundled profile at 30 FPS, the new game guide appeared by 33 s. By 55 s the game had presented at least 1,431 frames and was waiting at the new game selection screen.

### Imported kit on RP6

The test app had no bundled Asian profile. Imported unsigned kit 1.0.0 and built on the device. The Turnip run lasted 21 minutes including startup. It covered more than ten minutes of Korean gameplay from April to June 195. Cao Cao assigned duties, became sworn brothers with Dian Wei, won a debate against him and lost a mounted duel to Xu Chu. After advancing to May, loading the April save restored the date, action points and sworn brother relationship. Dian Wei then assisted with public order. The street encounter played twice. The historical reunion event ended with Zhao Yun joining Liu Bei.

The session report recorded 29.8 fps average, 23 fps 1% low and 38 stutters. Peak memory footprint was 4373 MiB. The longest frame took 1365.8 ms. The app reported 4.8 W average and a peak SoC reading of 96 C. Screen recording was active.

## Frame rate

The default is Game owned. The game requests interval 2 on a 60 Hz clock. The ordinary host cap does not change this build. Turn on **60 FPS (experimental)** under Game options and restart to try native 60 Hz. Turn it off and restart to restore the original timing. Frame generation was off throughout.

The restart option is specific to the Asian 1.1.3 main. It follows the [NX timing approach](https://github.com/seedds/nxnative/commit/7c4e297cd1373141f8bb29e78deffec45d719f79) and the local IPSwitch test for this build, informed by [FPSLocker Warehouse](https://github.com/masagrator/FPSLocker-Warehouse). The other region's function fingerprints do not match. The interval setter at main+0xf730 passes one refresh to NVN. The mode selection at main+0x4d93b0 and main+0x4d93bc stores index 1 and selects the corresponding 60 Hz entry in the 30/60 table for KTGL. All four expected instructions must match before the loader applies any change. Applying a fixed timing plan at both numeric caps would also change the 30 FPS path.

The option was tested with the profile bundled in a separate Android test app. An unsigned kit cannot add option patches to a stock app. The imported kit run above predates the option. Distribution of the new rows requires a signed kit.

| RP6, Turnip R8, docked | Average | 1% low | Median of frame time medians | Worst frame | Peak footprint |
|---|---:|---:|---:|---:|---:|
| Default | 29.7 fps | 24 fps | 33.36 ms | 1274.27 ms | 3328 MiB |
| 60 FPS option | 59.1 fps | 42 fps | 16.70 ms | 1174.21 ms | 2387 MiB |

These are separate short sessions including startup, menus and loading. Both loaded copies of the same April save and played the same three rounds of Cao Cao's mounted duel with Xiahou Dun. The first clash came 3.668 s and 3.667 s after the 3D scene began. Matching the charge and three exchanges by video timestamps gave relative speeds of 1.00, 1.01, 0.98 and 0.99. Turning the option off restored interval 2 on the next launch. Campaign battles and extended play at 60 FPS still need testing.

## Open

Both drivers logged unbound texture views. The vertex shader asks for 3D views of buffer textures (target 10, shapes 0x2 and 0x82). Logging stops after eight messages. Whether the draws sample those bindings is unknown. Both drivers also reported CPU expansion of indirect quads or line loops. The longer run additionally warned that non-vertex stages can read the recorded base instance on indirect draws. No visible defect was traced to these warnings on the tested route.

The system resource size is zero in the program metadata. The memory layout and used memory allowance are estimates from the other release. Army battles, audio quality, game speed against hardware, program 1 and transitions to it remain untested.
