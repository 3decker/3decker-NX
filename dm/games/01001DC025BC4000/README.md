# Toy Story 3 Complete Edition (`01001DC025BC4000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 9969656; by Christiano Guedes, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 1.8.0. The longest run is of 11 minutes. #882.
- No report of a problem.

## Status

- Digital Eclipse's Octane, Nintendo SDK 21.4.4, NVN.
- Builds: 1.0.3 (`v1`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `shader_octane`: the split knows the archives by their first bytes (`ssr_octane.py`).

## From the source profile (another app)

### Game version

- Update 1.0.3 (v196608) was tested, ported together with the base game. The base game alone has not been tried.
- The menus and hints showed in Portuguese in the test, though the port asked for `en-US` (`DM_LANG`); how the game picks its language was not looked into.

### Frame rate

- 30 fps (as on Switch) in the menus, the movies and the first level.
- On the Galaxy S23 Ultra: frame work p50 29 ms / p90 35 ms, 2.6% of frames dropped over about 6 minutes of play. The drops are short hitches in busy scenes: the game's render thread takes a whole core, and the phone holds that core at about half its clock once it is warm (69 °C).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Samsung Galaxy S23 Ultra SM-S918B (Snapdragon 8 Gen 2, Android 17) | Adreno 740 | system | 1.0.3 (v196608) | `v0.5.0` | playable: the publisher logos, the opening movie, the loading screens, the first level (a mission done), the game's save across restarts, the pause menu, the on-screen gamepad and a controller |

### Quirks and known issues

- **Short hitches in busy scenes** on a warm phone (see Frame rate). Playing while the phone is not charging, and out of a case, keeps it cooler.
- **Audio.** The game plays FMOD's sound on one output and the SDK's audio renderer on another. The renderer's catch-up frames (frames the host renders when the game updates twice with none in between) ran the voices ahead of their data and left one silent 5 ms block in every 3: a crackle in the movies and in play. The profile turns them off; the renderer opens with no effects, so it does not need them.
- **Skinned characters** (Woody, Bullseye, Hamm…) needed nx2android's `DM_VK_SCALED_FETCH=1`, which 3decker-NX does not have (it converts these formats by itself on Qualcomm's own driver, `DM_VK_VIN_SCALED_CVT`): the Adreno 740 cannot fetch their bone indices' format (`R8G8B8A8_USCALED`), and without the switch their pipelines are skipped, so they are not drawn and the game looks first-person.
- Not tested yet: past the first level, the Toy Box mode, and other devices.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
