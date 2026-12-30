# Rue Valley (`0100B5D0238B4000`)

> **3decker-NX:** profile from [CarloCamacho's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/1ead9b9f/dm/games/0100B5D0238B4000) (1ead9b9f, by CarloCamacho; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the intro and the motel street.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The base game, 1.0.0 (v0). Unity 2022.3.56f1 IL2CPP, FMOD, SDK 19.3.14, NVN. Modules `main`, `subsdk0`
(NintendoSDK_movie) and `sdk`. Plays on the Mac. No IPA has been built; iOS is untested.

## What it needs

Nothing beyond the profile the NSP script's survey guessed and one memory figure: no rewriter cuts, no
`patches.py`, no host change.

| Setting | Where | Why |
|---|---|---|
| 5 GB block: `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000` | [`game.tsv`](game.tsv) | virtual address memory: the NPDM declares 16 MB of system resource and `main` never sets a heap |
| `app_pool 0x80000000` (2 GB) | `game.tsv` | the heap check's 1 GB pool aborted the game at startup; 2 GB boots and plays ([Unity's allocator needs more than the pool](#unitys-allocator-needs-more-than-the-pool)) |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM's 16 MB system resource |
| `depth_mode zero` | `game.tsv` | the game calls `nvnDeviceSetDepthMode` with near = 0 (the heap check sees it), so its vertex shaders use the `main0_z` entries |

## Unity's allocator needs more than the pool

**Symptom:** the provisional 1 GB pool aborted the game 2 s into `nninitStartup`, before any present:
`nn::diag abort: Result 0`, call site `main+0xaa9424`. The instruction before it loads a string for the
assertion, and that string is **"cannot allocate system memory!"** — Unity's Switch memory manager, not
the game's own code.

**Cause:** the heap check sizes `app_pool` from what the game maps when it sets no heap: the alias region
ran to +4.25 GB of 4.38 GB, so it reported a 1 GB pool. `StandardAllocator::Initialize(nullptr, pool − used)`
then reserved that whole pool and Unity's own pools had nothing left to allocate from. The same shape is
documented for Advance Wars 1+2: Re-Boot Camp, whose malloc was starved by the check's 1 GB pool and ran
with 2 GB ([Sizing the pool and alias region for virtual address memory](../../../peanuts-docs/reference/memory.md#sizing-the-pool-and-alias-region-for-virtual-address-memory)).

**Fix:** `app_pool 0x80000000`. With it the game maps 2.00-2.25 GB and the alias region peaks at +3.25 GB
of 4.38 GB, so there is headroom left for later scenes. 2 GB is not a tuned figure — it is the first value
that boots, and the peak seen in the intro and the street does not yet say whether 1.5 GB would also do.

## Files and shaders

- RomFS: 71 files, 1.92 GB. 13 FMOD banks are 0.49 GB (the voice-over bank alone is 290 MB), 14 `.assets`
  with their `.resS` streams carry the rest, `Data/Managed/Metadata/global-metadata.dat` is 12.7 MB, and
  `Data/StreamingAssets/EOS/` holds Epic Online Services configs. Nothing red came from EOS in these runs.
- The split finds **4,449 stage shaders**: 2,144 vertex, 2,148 pixel, 156 compute and one geometry shader,
  from the game's Unity Shader objects in `Data/` plus the Unity player's own GLSLC output in `main`. All
  4,449 build for the Mac; `shader_pairs.tsv` holds 2,145 vertex/pixel pairs.
- A first `--platform mac` build on an M5 (10 cores) takes about 6 minutes: extract 5 s, rewrite 36 s,
  shader split 5 s, 4,449 Metal compiles 3 min 29 s, host and pipeline prebuild the rest.

## Frame rate and memory

- Menu and character creation: 114 draws a frame, whole frame 25 ms.
- The motel street: 448 draws a frame, 130 k translated instructions per draw, whole frame p50 24.8 ms and
  p95 58.4 ms over 2,251 frames of a scripted route, GPU time 3.6-11.8 ms.
- 2.00-2.25 GB mapped, alias region at +3.25 GB of 4.38 GB.

## Mac testing

Build with `scripts/build_ipa_from_nsp.py "<NSP folder>" -k <prod.keys> --platform mac`, then run the
command its last line prints, with `DM_WINDOW=1`. **Run windowed**: headless, the display link goes silent
and every `DM_NVN_SHOT` comes back byte-identical while the guest keeps rendering, which reads as a frozen
picture. Drive the menus with `DM_CTL` (a file the host polls); the route that works:

    A                              # title menu: New Game
    LRight~1.2  (×2)               # assign personality points
    Minus~3.0                      # "hold to wake up"
    A  (×40, 2 s apart)            # intro narration and the therapy session
    A                              # close the first street narration
    LDown~1.5  LLeft~1.5  LRight~2.0  # walk the motel street

- 2026-11-04, this profile on `main` (e250bb8b), `--platform mac`, windowed, no audio, M5: title menu
  (v0.0.9), New Game, the personality screen, "hold to wake up", the intro motel-room narration, the
  therapy-session dialogue, the first outdoor scene with the woman at the vending machine, then free
  walking on the motel street. **0 shaders missing from the map, 0 failed to load**, and no `[RED]` line
  other than the display link going silent while the window was in the background.

## Open

- The red car in the street carries a dithered fill and a thin outline, and the overhead wires draw across
  it. Either the car's highlight is the game's own interactable treatment and the wires are correctly in
  front, or both are a depth/alpha fault. Not investigated; it needs a hardware capture to compare.
- No prewarm list: `pso_manifest.tsv` is empty, so a `--platform mac` run builds its pipeline bases at
  start (the Mac app's archive would carry them).
- Audio: the runs behind this note had `DM_AUDIO=0`, so the FMOD banks and the voice-over path are
  untested.
- Saves, a second session from a save, and a long play session.
- iOS: no IPA built, untested.
