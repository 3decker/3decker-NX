# DOOM Eternal (0100B1A00D8CE000)

> **3decker-NX:** its author and others report runs on Android in another app (below); our own team has not run it here yet. Use Turnip: Qualcomm's own driver does not play it.

id Tech 7, SDK 12.3.1, NVN, Havok, Wwise. Shaders are NVN GLSLC outputs stored in Oodle Kraken-compressed `renderProgResource` entries inside `IDCL` v12 `.resources` archives (`base/gameresources.resources`, `base/gameresources_patch1.resources`, `base/gameresources_patch2.resources`; read by `dm/gfx/tools/shader_split.py`).

## Status

Plays on Turnip 27.0.0-R2 only (Odin 2 and Thor, Level 1, 21 minutes each): 60 fps in corridors and menus, 11.5 to 28 fps at the heaviest cathedral angles. The Qualcomm system driver does not play, and a run on `dev` with only #1371 to #1373 showed blank UI text and a CPU stall in open areas (Open).

## Tested on

- **AYN Odin 2** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13, Turnip 27.0.0-R2 / Vulkan 1.4.367):
  - 3D Main Menu and lighter corridors: 59.8-60.2 fps locked (16.7 ms, 0 dropped frames).
  - Level 1 ("Hell on Earth") active gameplay: p50 59.4 fps across 217 gameplay pace windows (11.5-27.5 fps in heavy 2,000-6,518-draw cathedral angles, up to 60.2 fps in corridors); 21.0 continuous minutes (66,104+ frames), no crash or deadlock; steady Vulkan memory p50 880 MiB (max 923 MiB), completely flat `VmHWM` (3,447,276 kB from minute 2.5 through minute 21.0).
  - All 5 DLCs (`0100B1A00D8CF001`..`005`) mounted and detected.
  - On `dev` `9b0dfea13` with this PR and #1371, #1372 only (2026-12-12): the smoke route (`smoke.tsv`) reaches the street at frame 6,010, 121 s after start; the street spawn view runs 7 to 9 fps (GPU 93 ms, 8,100 draws), interiors 28 to 60 fps; 10.5 minutes played (walking, two deaths and respawns), no crash, no `[RED]` kinds beyond the two the earlier builds print. Menu and HUD text draw blank (see Open). Under the default `audio_clock frames` the clock line reads fps / 60 in the heavy views and sound drifts up to about 370 ms ahead there.
- **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 12 GiB RAM, Android 13, Turnip 27.0.0-R2 / Vulkan 1.4.367):
  - 3D Main Menu and lighter corridors: 58.9-59.0 fps locked (16.96 ms, 0 dropped frames).
  - Level 1 ("Hell on Earth") active gameplay: 18.5-28.0 fps in heavy 4,500-draw cathedral angles (GPU busy 34.7-51.6 ms, replay CPU 21.5-40.2 ms), up to 59.0 fps in corridors; 21.0 continuous minutes (70,400+ frames), zero crashes, zero graphical glitches, steady Vulkan memory 877-908 MiB (placed pools 430 MiB, images 352 MiB, scratch 96-112 MiB), process footprint ~2,485 MiB.
  - All 5 DLCs (`0100B1A00D8CF001`..`005`) mounted and detected.


## Dynamic resolution and game clock <!-- PEANUTS -->

- **Dynamic resolution (`DM_NVN_REPORT_VALUE_TS`, recommended on every phone).** The renderer times its GPU work with two `nvnCommandBufferReportValue` reports 16 bytes apart, at the start and end of a command list (main 1.15: issued at `0x3289658` and `0x328cd04`, summed at `0x3288c4c`), and subtracts the 64-bit words at +8. A value report wrote only its 32-bit value, so the scaler (`0x3274308`; `+set rs_showResolutionChanges 2` prints `GPU msec` and `resolutionScale`) read `GPU msec: 0.0` and kept the full 1280x720. With the option the value report also records the GPU time at +8: the game reads 12.8 ms on the title screen and 31 to 33 ms in heavy gameplay, and lowers the resolution to its floor (0.49, 896x504) when the GPU falls behind. AYN Odin 2, Turnip 27.0.0-R2, the same Level 1 combat area: about 22 fps without, 26 to 33 fps with.
- **Game clock (`audio_clock own`).** The game steps by measured time: its adaptive tick (`com_adaptiveTick`, immediate mode, `0xd3a4a4`) sets the game rate from the last frame's duration read with `nn::os::GetSystemTickOrdered`, clamped between the frame cap (`com_adaptiveTickMaxHz`, written by the `target_i32` row) and 15 Hz. Counted by frames, the audio follower took the game for slowed below the cap (16 fps at a 30 cap read as half speed) and the sound ran up to 382 ms ahead. With `audio_clock own` it reads 0.98 to 1.01 of real time and the sound stays within 37 ms (10.5 minutes, Odin 2).

## Adreno 740 (Snapdragon 8 Gen 2): 30 fps by default <!-- PEANUTS -->

On the Snapdragon 8 Gen 2 the frame rate cap defaults to 30 (`recommend ... fps_cap=30`); 60 stays selectable. Occlusion queries are off and shader preambles are off on Turnip there. AYN Odin 2, Turnip 27.0.0-R2, GPU at 680 MHz, each pair at the same spot:

| Change | Off | On |
|---|---|---|
| `DM_VK_NO_OCCLUSION` (spawn hall, Level 1; "off" here had `DM_VK_OQ_SYSMEM=1`, not the default) | 16.0 fps, GPU 60.4 ms | 17.7 fps |
| `DM_VK_IR3_NOPREAMBLE` (same spot, occlusion off) | 17.7 fps | 21.8 fps, GPU 44.3 ms |
| `DM_NVN_REPORT_VALUE_TS` (off: a view past the 171 m marker; on: combat views, not the same spot) | 22.1 fps, scale 1.0 | 26 to 33 fps, scale 0.49 |

Not measured yet: occlusion counted with the default `DM_VK_OQ_SYSMEM=0` at that spot, so how much of the first row's gain is the queries and how much is `DM_VK_OQ_SYSMEM=1` is open. The recommended pair (occlusion off, no preambles) is the configuration every run below used.

Why not more than 30 on this chip: the heavy views are bound by the number of draws, not by pixels.

- Forcing the resolution at one view (`rs_forceResolution`): 22.1 fps at 1280x720, 25.3 at 913x513, 27.7 at 704x396. A third of the pixels gains a quarter of the frame rate.
- At the scaler's floor (896x504), the Level 1 street with all three changes still takes 61.7 ms of GPU a frame (15.7 fps) for 10,702 draws: the depth pre-pass 25.7 ms, the G-buffer 14.4 ms.
- Cutting the game's own detail with console variables (`r_skipShadows 1`, a larger Umbra culling threshold, shorter light and decal fade distances, no particles, scattering or contact shadows) brings the same view to 39.8 ms and 23.1 fps (5,973 draws).

So the heaviest views stay under 30 whatever the resolution or detail, and the lighter ones (corridors, menus) hold 30 with room to spare. A 60 cap there gives uneven pacing (16 to 60 fps from view to view) for no gain in the views that matter. The system driver is not covered (Open).

## Uniform buffers (3decker-NX)

The game binds 64 KiB for every uniform buffer and its shaders read a few hundred bytes of each. With `DM_VK_UB_EXTENT` (an `option` in `game.tsv`, off on every phone until we have run it on one; the player can turn it on in the game's settings) only those are copied: [Uniform buffers of 64 KiB copied for shaders that read a few hundred bytes](../../../peanuts-docs/reference/rendering.md#uniform-buffers-of-64-kib-copied-for-shaders-that-read-a-few-hundred-bytes-android). A player's run on an AYN Odin 2 (Turnip 27.0.0-R2), at the street where Level 1 starts: 8.1 fps without, 12.5 with, the replay's CPU 116 and 70 ms, 30 minutes without a fault. Not run here. To compare: that view, standing still, with the option on and off.

## Green, then black (3decker-NX)

Seven players sent the same thing from seven phones (Adreno 650, 732, 740 and 825, Mali-G1; five Turnip builds, PanVK and the system driver; 1.9.1 to 2.1.3): a green screen at the start, then black with sound.

- **Cause:** id Tech 7 keeps every material's texture handle and sampler ID as two words of its own uniform buffers (handle type 2, `fp_t_cb393221_2165C594`). The shader build read a type-2 handle only where the texture's word is in the driver's table, so 16,789 bindings of 3,980 of the 8,409 shaders had no slot and read as zeros. The intro movie's four planes as zeros are green (YUV 0, 0, 0), and the menus and levels are black. A player's log on a Mali shows it: 2,396 of the 2,396 textures of 599 frames of the intro named none.
- **Fix:** `shader_type2_ubo on` (after peanuts-native #1371, which 0.2.2.1 took back because its library version had not moved; its author saw logo, panels, the menu's scene and the level with it, and black without it, on an AYN Odin 2). The shaders are made again on the next Prepare.
- **Text:** the letters are in a 1024x1024 R8 texture with the `IMAGE` flag in a virtual pool, which the CPU fills. `DM_VK_VPOOL_IMAGE` (after peanuts-native #2453) reads it from there. Its testers saw every label appear with it.
- **Not run on a phone here.** To check: the intro movie, the title, the menu's text and the first street.

## Vertical lines (3decker-NX)

On the Adreno 840 with Turnip, thin vertical lines stand about every 32 pixels.

- **Cause:** not known. `TU_DEBUG=noubwc` removes them with every Turnip build its reporter tried (peanuts-native #3845).
- **Workaround:** the option `DM_VK_TU_NOUBWC`, which is that flag, recommended there only. It uses more memory.
- **Not run on a phone here.** To find the cause: whether `DM_VK_UBWC=0` (no compression for the images the replay makes) removes the lines without the option, and then which image.

## Dark blocks near lights (3decker-NX)

On the same phone, clusters of lights go dark for a frame when the dynamic resolution changes. `DM_VK_POOL_FB_NOW=2` (off; an advanced setting, not run on a phone here) is the fix its reporter measured: [A target's pool slots read as zeros until the read is reported](../../../peanuts-docs/reference/rendering.md#a-targets-pool-slots-read-as-zeros-until-the-read-is-reported-android).

## Builds

- `v983040` (1.15): `main=3aaa4d3e5a1a0f88aebdb473568ed36d`, `sdk=2217a4a3c1f3c883278de72f8b008224`.
- `v917504` (1.14, 3decker-NX): `main=b059c2c77ad834b8a0a36b43b69d4b41`, the same `sdk`. Not run on a phone here. Checked on a PC against a dump of it:
  - **Shaders:** the split of its three `gameresources` archives gives this folder's four tables byte for byte: the same 8,409 shaders, none missing. It stays out of `shader_versions`, so a library made for 1.15 keeps its inputs; the phone splits 1.14 whole and finds the same tables.
  - **RenderSubmit patches:** the same two places, 0x200 lower. The 1.15 patches come from commit `c3e18c7e3` (igawa6/peanuts-native #1373), which also names the code around them; each address has its match in 1.14: the function the `RenderSubmit` thread runs (`0x3298ff4`, here `0x3298df4`), the producer's write of the job handle (`0x32983b4`, here `0x32981b4`) and its write of the function and argument (`0x32983d8`, here `0x32981d8`). The first patch, `0x3298e40`, is inside that function.
  - **Left alone:** `0x329823c`, in the producer's own inline branch (callers that are not job workers), has the same two instructions: that branch never stores a handle. Read from the code, not from a run. Not ruled out: the threads that reach the producer through `0x3294358` and `0x32ab2dc` were not traced; one running inline while a worker's frame is still pending could submit the same handle twice, a different race that swapping these two instructions would not fix.
  - **Frame rate rows:** the same addresses. 1.14's `main` registers there `rs_force460` (`0x78dac38`), `rs_raiseThreshold` (`0x78da3c8`), `rs_dropThreshold` (`0x78da350`), `rs_raiseMilliseconds` (`0x78d9f78`), `rs_dropMilliseconds` (`0x78d9f00`) and `com_adaptiveTickMaxHz` (`0x6a12f38`).
  - Players on 1.15 prepare nothing again: a key made before 1.14's cuts were added still counts (`scripts/pack_android.py` `patch_rows_then`).
  - **To check on a phone:** the start, the title, Level 1 at caps of 30 and 60, and the log's `DM_FPSLOCKER` rows taken for this build. A 1.15 save does not have to load in 1.14.

## Open

- **Qualcomm system driver (`driverID 8`, Thor): not playable.** It boots to the 3D main menu (~47.5 fps) and enters Level 1 at ~9.5 fps. 5 `GMEM_MAP` compute pipelines fail to compile (`VkResult -13`), and volumetric fog shader `8feae373769d84fc` bindings 7/8 log `no view of shape 0x82 (storage)` on `80x45x48` `format 0x3f` (`B10G11R11`) 3D textures.
- **Heavy depth-prepass draw count on Turnip:** opening Level 1 angles submit ~3,000 depth-prepass draws (`507d6f7ae05c20f2`) with ~2,400 occlusion queries per frame (~29 ms GPU in sysmem mode), limiting those heavy angles to ~19-28 fps while lighter corridors and menus lock at 59-60 fps.
- **UI text and an open-area CPU stall:** on `dev` `95eabf40` with only #1371 to #1373, menu and HUD text drew blank and an open area ran at 4.3 fps, CPU-bound (reported on this PR, 2026-12-02). The runs above were made on a local build with changes that are not in this PR, on an older runtime.
