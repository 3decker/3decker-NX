# SUPER ROBOT WARS 30 (Korean version) (`0100ECB0129BE000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 33f9da9; by Raymond Liang, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 830), app 1.8.3. The longest run is of 2 minutes. #1609.
- No report of a problem.

## Status

- Engine not recorded, Nintendo SDK 11.4.3, NVN.
- Builds: 1.2.3 (`v655360`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.2.3 (`v655360`), from the Korean SKU, as separate files in the folder: the base game and this update (the SKU ships them as one 14.24 GB XCI
  with 15 DLC; the tested install split it into NSPs).
- The console runs the update's Program NCA, and so does the port: the base game's code with the update's files parks on a black screen (the porting log in
  `android.tsv` has the thread dump).

### Frame rate

- 60 fps on the map, as on the Switch.
- 30 fps in battle, as on the Switch: entering a battle the game sets present interval 2 and sets 1 again when it ends. On the Y700 with Turnip the battle
  holds 29-30 fps (replay 0.3-4 ms a frame, GPU 15-20 ms); in the heaviest animations the GPU takes about 32 ms a frame and the game falls to 16-21 fps.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 TB321FU (Snapdragon 8 Gen 3, Adreno 750, Android 16) | Adreno 750 | Turnip (Mesa 26.3-devel, `libvulkan_freedreno.so`) | 1.2.3 (v655360) | `v0.5.0` | plays: the title and anniversary screen, the menus, a save loaded from the title, the battle map and battle animations, saving |

The device's own Qualcomm driver runs the port too, but its replay took 40-55 ms a frame in battle (6-15 fps); Turnip cut that to 0.3-4 ms.

### Quirks and known issues

- The battle's 30 fps is the game's own frame rate (present interval 2), not a port limit.
- The heaviest battle animations miss 30 fps on the Y700 (GPU about 32 ms a frame); the GPU's highest clock (`DM_GPU_TURBO=1`, a switch of nx2android that 3decker-NX does not have) is being tried for them.
- There is no 60 fps patch yet: the battle's frame rate and its clock would have to be raised together.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
