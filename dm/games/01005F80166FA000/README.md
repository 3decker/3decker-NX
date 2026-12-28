# Senren * Banka

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1781](https://github.com/igawa6/peanuts-native/pull/1781) (75fc7d61, by CerberusRev; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update v327680 is accepted.

## Status

The tester reported that the opening passed on Android with Turnip and the Qualcomm system driver. Both logs passed launcher readiness and recorded zero failed Vulkan pipelines in their final summaries. The Turnip run recorded 24 save commits and activity from the 1920x1080 VP9 video and Vorbis audio decoders. The Qualcomm run found an existing save directory and recorded two save commits.

The profile uses game-owned pacing. At the app's 60 FPS setting, the host kept the game's own present interval. Both runs had a median of 59.2 FPS across logged pacing windows. The longest whole frame was 830.7 ms at 10.02 s on Turnip and 817.7 ms at 8.88 s on Qualcomm.

## Tested on

AYN Odin2 Portal, Snapdragon 8 Gen 2, Adreno 740, 11.0 GiB visible RAM and Android 13 (API 33). The Peanuts Native 0.1.11-dev test app used host commit `df7fcac653dd`.

| Driver | Logged duration |
| --- | --- |
| Turnip 27.0.0-R2, Mesa `2648b2059f`, Vulkan 1.4.367, driver `0x6863063` | About 14m52s |
| Qualcomm system, build `69e13475cb`, Vulkan 1.3.128, driver `0x802a4035` | About 3m19s |

## Builds

Switch title `01005F80166FA000`, update `v327680`. The package targets this update. The engine is Unity 2020.3.30f1 IL2CPP with Nintendo SDK 13.3.5, NVN and FMOD.

| Module | Build ID |
| --- | --- |
| `main` | `2edca103d6890c050091e33812fe8c91` |
| `subsdk0` | `d0f13015e5badf2243d60a2bc9b978dd` |
| `sdk` | `3644a6760469451cabc99f00c540acc2` |

## Shaders

The full split found 6,389 stages and 3,167 variation pairs. The targeted split read 2 of 37 RomFS files. The original split verification found byte-for-byte matches in `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv`.

## Memory

The NPDM declares 16 MiB of system resource. The rest of the profile's memory layout was initialized from AI: THE SOMNIUM FILES - nirvanA Initiative as a survey estimate.

## Open

- Record full and targeted split elapsed times, peak process memory and measured game speed.
- Document the furthest scene on each driver, the in-game reload result and the visible and audible playback checks. Later routes and companion behavior remain unverified.
- Collect independent fresh-cache pipeline-key exports for both drivers. Qualcomm started with 38 keys already present.
