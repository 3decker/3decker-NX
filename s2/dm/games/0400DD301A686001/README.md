# LOLLIPOP CHAINSAW RePOP Nintendo Switch 2 Edition (`0400DD301A686001`)

> **3decker-NX:** profile from [seedds/nxnative's open pull request #4160](https://github.com/seedds/nxnative/pull/4160) (95735cbe, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: a Mac run of 12 minutes at 60 fps.
>
> - Only the base game 1.21.1 (`v0`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.21.1 over the base game, from the NUP; SDK 20.5.17 (Ounce). Unreal Engine 5 on its Switch 2 renderer (the `SF_GLSL_SWITCH2` shaders), NVN2, DLSS, and the SDK's movie library (`subsdk0`, which `main` imports from). The paks are version 11 with IoStore containers, so the shaders sit in Oodle-compressed shader code archives (40,566 of them: 4,555 engine-global, 36,011 the game's), which the NSP script decodes by booting the game on the Mac, as for [Octopath Traveler 0](https://github.com/seedds/nxnative/blob/95735cbe/dm/games/01005270232F2000/README.md).

Status: brought up on the Mac from the NSP script's provisional profile, which needed nothing added to it: the address-region check boot, then a 12-minute operator session (42,687 frames) with the opening cutscene and play at ~60 fps (frame time p50 16.7 ms, GPU p50 7.8 ms), no crash, no audio underruns. Battles, saving and the rest of the game are not tested beyond that session.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `depth_mode zero` | [`game.tsv`](game.tsv) | the game sets near = 0 when it initialises its NVN device (found in the address-region check boot): the pipeline bases made before it runs use the `main0_z` vertex entries |

Nothing else: the provisional profile's memory layout, module list and shader groups carried the boot and the session unchanged.

## What was found on it

- Unreal's engine region: in its first 15 s in `nnMain` the game's regions reach alias +62.06 GB, past the profile's 4.38 GB alias region only by Unreal's engine region, which the host's gate on the store of its size fits (the same mechanism as Octopath Traveler 0, [memory](../../../../peanuts-docs/reference/memory.md)). Its allocator, an `FMallocBinned3`, runs on a host malloc zone (the rewriter's engine-wide cut).
- In play the session held resident ~4.9 GB and GPU allocated ~3.0 GB (frame 42,600), with 4.2 GB of textures in the sharing table; no memory pressure events, no trims.
- Two `[RED]` audio lines in the session: audio #2's device did not call back for ~210 ms twice while playing; the silent sink stood in and the AudioUnit retry recovered both, with 0 underruns over the session.
- One hitch of 236 ms at frame 42,159 with 8 new pipelines and 22 texture uploads (a level change's cost landing on one frame); the frames around it are at the 16.7 ms hold.

## Playing on the Mac

The NSP script prints the run command after a `--platform mac` build; the build folder is `/Volumes/ExtremeSSD/0400DD301A686001_build`:

```
cd /Volumes/ExtremeSSD/0400DD301A686001_build/run && \
DM_ROOT=/Volumes/ExtremeSSD/0400DD301A686001_build \
DM_ROMFS=/Volumes/ExtremeSSD/0400DD301A686001_build/extract/v0/RomFS.img \
DM_SAVE=/Volumes/ExtremeSSD/0400DD301A686001_build/run/save \
DM_TEMP=/Volumes/ExtremeSSD/0400DD301A686001_build/run/temp \
DM_MSL_DIR=/Volumes/ExtremeSSD/0400DD301A686001_build/shader/cache \
DM_FONT_DIR=/Volumes/ExtremeSSD/0400DD301A686001_build/font \
DM_OBSOLETE=/Volumes/ExtremeSSD/0400DD301A686001_build/obsolete \
DM_AOC_DIR=/Volumes/ExtremeSSD/0400DD301A686001_build/aoc \
DM_NVN_SHMAP=/Volumes/ExtremeSSD/0400DD301A686001_build/profile/0400DD301A686001/shader_map.tsv \
DM_LANG=en-US DM_WINDOW=1 DM_AUDIO=1 \
/Volumes/ExtremeSSD/0400DD301A686001_build/tools/dmhost /Volumes/ExtremeSSD/0400DD301A686001_build/patched_v0
```

## Open

- The profile is the survey's guess, carried by one boot and one session: no key in it was tuned by hand, and no rewriter patch was needed for build `4da9e54d`.
- Battles, saving, loading and every area past the opening are untested.

## 3decker-NX: the GPU hang (being tested)

Reports #3004 (Adreno 740, Turnip c5ef4bd) and #3905 (Adreno 830, Turnip v27 R4) lose the device at about the same place, frames 1348 and 1449: one graphics submission of 2,875 and 2,403 draws does not end in the driver's 2 s. The log names neither the pass nor the dispatch, so the cause is not known. Each also leaves one storage buffer unbound (`0x40736b0000`, `0x4073730000`: guest addresses, not in placed memory); an unbound buffer reads 0 and cannot fault, and nothing ties it to the hang. The next report names the last pass or dispatch the GPU finished: the option **Note where the graphics stop** (`DM_VK_CRUMBS=2`) is on by default, as in Resident Evil Requiem; it costs two barriers a dispatch and pass and can be turned off.
