# Metal Gear Solid: Master Collection Version

> **3decker-NX:** profile from [NamelessSaint8's fork of shirai91/nx2android](https://github.com/shirai91/nx2android/tree/51cf5dd3/nxnative/dm/games/0100C1301A9C2000) (51cf5dd3, by NamelessSaint8; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's: what this page says below.
>
> - Only the update 3.0.0 (`v458752`) is accepted.
> - `DM_FRAME_RATE_MENU=game` left out: a frame rate choice in its menu.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.0. The longest run is of 13 minutes. #6323.
- It runs, with 1 to 3 stars: 1 report.
- No report of a problem.

## Android 3.0.0

English (UK) reached controllable gameplay in the Dock on the Lenovo Legion Y700 TB323FU. SurfaceFlinger measured 60.00 displayed FPS over 25 seconds, with a 16.67 ms 99th-percentile interval and zero gaps over 50 ms. The PlayStation game retains its original animation cadence. Select English (UK) to play offline with the tested inputs. The English (US) and Japanese options require language add-ons. Save and reload after the Heliport remain open.

The Android pause menu shows **Game controlled**. This preserves the pacing requested by the guest, including during movies and menus.

## Build all three games

Use a directory with the collection cartridge dump and the three matching updates. Keep the packages, keys, APKs, and data packs on the game drive. MGS1 needs a Mac with Apple silicon and Xcode to capture the launcher’s runtime GLSLC shaders. The version and main build ID must match the profile. The two sequels enter gameplay through program 1.

| Game | Application ID | Program index | Update ID | Version | Main build ID |
| --- | --- | ---: | --- | --- | --- |
| Metal Gear Solid | `0100C1301A9C2000` | 0 | `0100C1301A9C2800` | `v458752` (3.0.0) | `DEAE4D8E5ADC90E1AE5D7AF59136BEB9` |
| [Metal Gear Solid 2](https://github.com/shirai91/nx2android/blob/51cf5dd3/nxnative/dm/games/0100A4301AA0C001/README.md) | `0100A4301AA0C000` | 1 | `0100A4301AA0C800` | `v720896` (2.1.0) | `96FD1D180978C2FFEDFBB7183AD38809` |
| [Metal Gear Solid 3](https://github.com/shirai91/nx2android/blob/51cf5dd3/nxnative/dm/games/010047F01AA10001/README.md) | `010047F01AA10000` | 1 | `010047F01AA10800` | `v786432` (3.0.0) | `278093478A0A4A591946B7EB33ED0AB1` |

Run from the nxhost checkout. Set `inputs` to the directory with the XCI and updates and `out` to a fresh directory on the game drive.

```bash
.venv/bin/python -m porter port "$inputs" --keys "$keys" --out "$out/MGS1 3.0.0" \
  --title-id 0100C1301A9C2000 --program-index 0 --version v458752
.venv/bin/python -m porter port "$inputs" --keys "$keys" --out "$out/MGS2 2.1.0" \
  --title-id 0100A4301AA0C000 --program-index 1 --version v720896
.venv/bin/python -m porter port "$inputs" --keys "$keys" --out "$out/MGS3 3.0.0" \
  --title-id 010047F01AA10000 --program-index 1 --version v786432
```

Each run uses the cataloged profile and writes an APK and a matching data pack. The Y700 tests used adopted microSD for APKs and private files and portable microSD for game data, logs, and captures. The local collection's `Android/Release Candidate 1` directory holds the tested packages, capture evidence, cheat references, and SHA-256 manifest.
