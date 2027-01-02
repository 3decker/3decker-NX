# The House in Fata Morgana - Dreams of the Revenants Edition (`010016101100A000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010016101100A000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the opening.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch base game 1.0.0 (`v0`). Unity 2017.4.33f1 IL2CPP with FMOD, Nintendo SDK 9.3.1, and NVN 53.313. The game loads `main`, `subsdk0` (NintendoSDK_movie), and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.0.2. The longest run is of 4 minutes. #3654.
- No report of a problem.

## What it needs

| Setting | Why |
|---|---|
| `sys_resource 0x0` and the 4 GiB layout in `game.tsv` | The NPDM declares no system resource. Unity's 3.14 GiB heap request fits in the 3.25 GiB heap region. |
| `depth_mode zero` | The game sets near depth to zero before its first draw. Pipeline prebuild uses the same vertex entry point as live rendering. |
| `romfs_marker Data/StreamingAssets/AssetBundles/Switch/bgimage` | Identifies the game's RomFS by its background image bundle. |

The existing Unity shader splitter finds 417 shaders, including 12 compute shaders. The Mac development build compiled all 417. The rewriter recognizes Unity's `vSyncCount` getter but cannot locate a writable setting through it. This profile uses the game's original present interval of one refresh.

## Mac controls

Use the arrow keys to select a menu entry, `J` to confirm or advance, and `K` to go back. Select the main story, then **Start**. Set `DM_METAL_HUD=1` to show the Metal HUD.

## Testing

- On an Apple M6 Mac mini (macOS 27.2.1, Xcode 27.2), the development host booted to the title at 1920×1080. Scripted controller input started the main story, played the 24 fps H.264 opening movie, and advanced the opening narration. The 58-second check exited cleanly with no `[RED]` lines. CoreAudio reported zero underruns across its five logged batches of 2,000 callbacks in that run.
- Actual on-screen presentations averaged 60.0 fps over 8 seconds at the title, 59.8 fps over 15 seconds during the movie, and 59.2 fps over a 6-second opening-narration sample that included a screenshot capture. All three samples used the game's default timing.
- Later stories, save reload, and iOS gameplay remain unverified. Final Mac app and iOS package builds were skipped.
