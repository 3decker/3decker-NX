<!-- PEANUTS: DRAGON BALL: Sparking! ZERO (010035F022078000) -->
# DRAGON BALL: Sparking! ZERO (`010035F022078000`)

Base 1.0.0 (`v0`), SDK 14.3.0 (`14_3_0`), Unreal Engine 4.27 (IoStore containers beside `.pak` archives, `FMallocBinned3`), NVN, CRIWARE sound and Sofdec VP9 movies.

<!-- PEANUTS: 60 fps (patches.tsv) -->
**Status:** boots and plays battles on Android (tested on Xiaomi `25053PC47I`, Adreno 825, Turnip `Turnip_Adreno_Driver_T30_Mr_Purple_666_` and Qualcomm system driver) at 60 fps (`fps_target 60`, `fps_modes 30,60`, [`patches.tsv`](patches.tsv) bypassing `bUseFixedFrameRate`; 30 on 2.0.76 only) with sound, movies and save commits working.

## Builds

| Version | Display | `main` | `subsdk0` (`NintendoSDK_movie`) | `sdk` (`nnSdk`) |
|---|---|---|---|---|
| `v0` | `1.0.0` | `764daf48e0d3500e369c1baffa5159d6` | `c781dd63daf0ddcdb9975da50a198f93` | `2aef2cffb104ee7c9e212fd2f4c731e9` |
| `v327680` | `2.0.76` (Android bring-up) | `68edafd68c7bc1a1af50b82aac838018` | `c781dd63daf0ddcdb9975da50a198f93` | `2aef2cffb104ee7c9e212fd2f4c731e9` | <!-- PEANUTS: 2.0.76 bring-up -->

<!-- PEANUTS begin: 2.0.76 bring-up -->
### Update 2.0.76

The build IDs and update shader metadata come from [nxnative at `2f959ede5f1e`](https://github.com/seedds/nxnative/tree/2f959ede5f1e08f10fe214e2e61933a051bdd515/dm/games/010035F022078000) (MIT, seedds and contributors). Its notes identify Unreal Engine 5.1.1 and describe a macOS run into the tutorial with six add-on packages. Two add-on notices appeared, and character selection with add-on characters is still open there.

The combined map has 15,293 keys. Of those, 13,318 are shared, 451 belong to `v0` and 1,524 belong to `v327680`. Version-only sources carry `/v0/` or `/v327680/`, so a pack may omit the other version's keys. The map keeps the base package slots and appends the new keys in Peanuts' package groups. Both source profiles have the same compute facts and empty supplemental pipeline-pair tables. The ordinary vertex/pixel table is the union of the two observed pair tables.

Local NUP imports confirmed the three Build IDs for each version. The Oodle split matched all 13,769 base keys and all 14,842 update keys. The facts and pairs from both splits matched the profile. The update NUP imported 12 add-ons. The Android rewriter found both allocator constructor calls and the Unreal engine region in both versions. It applied the 11 fixed-rate cuts to the base build only.

On an AYN Odin 2 Portal (Android 13, Adreno 740, Turnip T30 `26.3.0-T30-1.4.359`), the update loaded all 14,842 shaders and the game enumerated 12 add-on packages. Both Anime Music Pack files mounted and the game showed the applied-content notice. An offline match in City Ruins used Gohan Beast and Goku (DAIMA), Super Saiyan 4, and reached the victory screen with save commits. The sampled frame rate in combat was around 30 fps. The match had no time limit, and simulation speed was not measured.

A separate device job in a new folder finished with `try_anyway=false`. Its split matched the v327680 profile and its pack listed all 12 add-ons. The Android packer reused matching rewritten modules and shader data from its cache.

On the same Odin, Qualcomm 676.53 (Vulkan 1.3.128) reached the menu and entered City Ruins. The selection background rendered green and the fighters rendered as black silhouettes. The match crashed in the driver's `vkCmdPushDescriptorSetKHR`. A repeat with background pipelines disabled still showed black fighters. Turnip T30 completed the match on this device.

With the base NUP, a separate save and Turnip T30, the same APK loaded the v0 library with zero add-ons and reached the tutorial. Five-second tutorial samples measured 59.9–60.1 fps. On the same Odin, three starts of v0 with Qualcomm 676.53 crashed before combat, including one with synchronous pipeline creation. Two reached the menu and drew recognizable character models. The reported fault PCs were in the guest main module. A later test on Turnip T30 confirmed Teen Gohan's Super Saiyan 2 proficiency star persisted after restarting.
<!-- PEANUTS end -->

<!-- PEANUTS: frame-rate behavior by game version -->
## Frame rate

- **30 fps choice (3decker-NX, 2026-12-19, report #12; untested on a device):** `fps_modes 30,60` offers 30 fps beside 60 and Game owned for phones that cannot hold 60 (a Snapdragon 8s Gen 3 / Adreno 735 averaged 45 fps with drops to 17, CPU-bound). On 2.0.76 the 30 cap reaches the two `fpslocker` rows through the frame limit (`hle_fpslock.c` `fpslocker_tick`, `limit_raw`): `target_f32` writes `GEngine->FixedFrameRate` = 30.0 and `vsync_u32` writes `rhi.SyncInterval` = 60 / 30 = 2 (`fpslocker_rows.h`), the game's own 30 fps timing, and the FPSLocker rows replace the host's other engine writes while they apply. The live switch below (Land of the Kais) already measured 30 at the clock's normal speed. On 1.0.0 the `patches.tsv` cuts keep the battle step at 1/60 s and no `fpslocker` row matches its `main`, so a 30 cap would only pace the presents and run battles at half speed: the launcher offers 30 only for a pack whose `main` build an `fpslocker` row names (`Profile.fpsModesBelow60`); 1.0.0 keeps Game owned and 60. To check on a phone: 2.0.76 at 30 fps, the battle clock against wall time, sound and movies.
- **Base 1.0.0:** 60 fps (`fps_target 60`, `fps_modes 30,60` with 30 hidden for this build, [`patches.tsv`](patches.tsv) on `v0` `main` `764daf48e0d3500e369c1baffa5159d6`).
- **Update 2.0.76:** The build-gated `fpslocker target_f32` profile row writes `GEngine->FixedFrameRate` for `main` `68edafd68c7bc1a1af50b82aac838018`. The game's setter at `main+0x1e1e904` follows the GOT slot at `main+0x8dbfb40` to the global that holds the `GEngine` pointer and writes the rate at `GEngine+0x9c8`. A second build-gated FPSLocker row writes the interval to both copies of Unreal's `rhi.SyncInterval` through the value pointer at `main+0x99ab2e8`. The 60 fps mode uses a one-vsync interval. The v0 code cuts apply to the base build.
- On the Odin 2 Portal with Turnip T30, a timed 2.0.76 match at the 60 fps target showed the battle clock going from 42 to 26 in 15.93 seconds of wall time. The rebuilt Android host applied the lock from the profile and showed 60 fps in active combat with a separate test save. A subsequent full timed match on Planet Namek in that APK reached the victory scene and saved. Combat windows measured 58.9–60.0 fps, and the clock went from 179 to 4 in 182.90 seconds of wall time. Start and victory scenes played, and the audio stream reported zero underruns in 58,000 callbacks between match launch and the result save. The tester confirmed that music and hit effects sounded balanced. A separate Cell Games Arena match at 60 fps matched the sampled introduction shots and Goku victory pose in a PC recording with the same lead fighters. The tester reported smooth playback and no perceptible speed-up in the cinematics they tried. The victory scene's duration and a direct Switch comparison remain unmeasured. With Game owned on the same hardware and stage, the same lead fighters reached the same victory scene at 29.6–30.0 fps. The clock went from 177 to 3 in 177.92 seconds of wall time. The reserve lineup and fight events differed across runs. In one Land of the Kais match, a live switch from 60 to 30 and back to 60 fps gave clock readings of 55 to 44 in 10.992 wall seconds, 40 to 22 in 18.015 seconds, and 18 to 2 in 16.806 seconds, respectively.
- A Peanuts Native 0.1.9 development APK ran 2.0.76 on the same Odin with Turnip T30. The profile applied 60 fps to Unreal automatically, mounted 12 add-ons, and reused the ABI-compatible shader library with matching profile inputs (14,842 shaders, 23,200 modules). The tester played several DAIMA fighters. The tester also confirmed that selecting Game owned in the in-game Performance menu returned 2.0.76 to 30 fps. The log recorded 58.9–60.1 fps once gameplay was underway (16.6–17.0 ms) and no pipeline creation failures in the sampled interval.
- An Android APK built from Peanuts dev at deb63c9b4236 with the original host-table lock played 2.0.76 on the same Odin and Turnip driver using the existing ABI-compatible shader library. It mounted 12 add-ons and measured 59.0–60.0 presented fps in the sampled City fight, with no pipeline creation failures reported.
- A follow-up APK built from Peanuts dev at bb79ff017d50 exercised both build-gated FPSLocker rows on the Odin 2 Portal with Turnip T30. Version 2.0.76 mounted 12 add-ons and presented 59.4–59.5 fps (16.8 ms) in the sampled City fight, using the existing ABI-compatible shader library. Selecting Game owned was queued for the next start. After relaunching, FPSLocker was disabled and the same fight mode ran at around 30 fps.
- The following engine settings and code cuts describe the base build.
- `DefaultEngine.ini` sets `bUseFixedFrameRate=True` and `FixedFrameRate=30.0`, while `SwitchDeviceProfiles.ini` sets `rhi.SyncInterval=2`.
- Raising `t.MaxFPS` / `rhi.SyncInterval` (`hle_fpslock.c`) alone leaves the game at 30 fps; cutting only the 5 `bUseFixedFrameRate` (`[GEngine+0x9c4]` bit 6) branches in `UEngine::UpdateTimeAndHandleMaxTickRate` (`0x4094f30`, `0x4094fb0`, `0x4095190`, `0x4095248`, `0x4095278`) reaches 60 fps at 2× speed because 6 Spike Chunsoft functions (`0x17dbc80`, `0x17dcaf0`, `0x17ea0b0`, `0x1817390`, `0x196bf38`, `0x3b34398`) still read bit 6 and fall back to the 30 Hz step.
- Cutting all 11 bit-6 checks routes both `UpdateTimeAndHandleMaxTickRate` (elapsed `DeltaTime`) and Spike Chunsoft's `1.0f / 60.0f` battle step (`0x17dbc84`, `0x17ea0b4`) onto the 60 Hz path; `fps_modes 60` restricted the Android launcher selector to 60 fps (and `Game owned`) so the fixed 60 Hz battle step does not run fast at higher caps; 1.0.0 still gets only those two (the 30 above is for 2.0.76).
- Measured on Xiaomi `25053RT47C` (Adreno 825, Turnip `26.3.0-T30`, Android 17): `60.0` fps (`16.7 ms` frame time), `0` audio underruns across 62,000+ callbacks, and 1.00× battle clock speed (`180 → 171` in `00:09` real time).

### Below the cap (3decker-NX, not tried on a phone)

On 2.0.76 the rate row is `rate_owed_f32` with at most 2 steps: when the phone does not hold 60 (under about 58 fps) the row writes 30, the step the game ships with, so the fight runs at 30 fps and full speed instead of slower than the clock; it tries 60 again after 4 s, then 8, 16 and 32 ([how](../../../peanuts-docs/reference/frame-rate.md#a-game-with-a-fixed-step-runs-slow-when-the-phone-does-not-hold-the-cap-android)). While 60 holds, and at the 30 cap, it writes what it wrote before.

- **This row is the step:** 2.0.76 has no code cut, and between 60 and 30 the host changes only this value and the present interval. The live switch above, in one match, took 11 s of battle clock in 10.992 s at 60 and 18 s in 18.015 s at 30: normal speed at both. A battle step that did not follow the value would run at half or double speed at one of the two. It is also the engine's wait, which is why the host treats it as such (a frame of two steps lasts two vsyncs). `rhi.SyncInterval`, the other row, is only a present interval and stays at the cap. That same switch shows the value may change in a fight.
- **Two at most:** one step of 1/30 s is the longest the game was made for. Under 30 fps, and at the 30 cap, it slows as before.
- 1.0.0 has no row: its battle step is a 1/60 constant, so nothing changes there.
- **To check on a phone:** the battle clock against a stopwatch at the 60 cap on a phone that gives 40 to 50, and whether the tries at 60 are felt.

### Slow motion after a few minutes (3decker-NX, sin probar en 3decker-NX)

Upstream issue [#2585](https://github.com/igawa6/peanuts-native/issues/2585): after about two minutes, or from the second match, the game drops to 40 to 48 fps and runs in slow motion. Its frame work grows with texture follow's `registered` count (past 35,000 within minutes; a `TextureInitialize` on a still-live object registers it again without removing the old entry), while the GPU time stays flat. Three players' runs with `DM_VK_TEX_FOLLOW=0` held 59 to 60 fps for 7 to 10 minutes, and the rule had taken nothing in this game (`flushes marked 0.00`).

So the profile has a **Slow motion fix** game option (`DM_VK_TEX_FOLLOW_OFF`, which the replay reads as `DM_VK_TEX_FOLLOW=0`), recommended on for every phone. A profile `option` row can only pass `1`, hence the separate switch. It goes once the stale entries are removed for every game and a 10-minute run keeps `registered` flat. The removal is in since 1.6.3 (`ft_del` in `nvnTextureInitialize`'s live-object branch and in `nvnTextureFinalize`, `hle_nvn.c`, from Peanuts PR #3689); the option stays on until that run is done with it off.

## Mali: frames of 200 ms (report 3575; being tested)

On a Mali-G1-Ultra (app 2.0.1, system driver), after nine minutes, frame after frame took 190 to 230 ms and some 400 to 460. The `[longframe]` lines give it to `texture prepare`, part `pool reads and pruning`; the wait of 204 ms on GPU fences is the game waiting for that work, not its cause.

- **What it is:** that part of `vka_tex_prepare` also runs `bc_sync_flush_locked`. The game's two virtual texture tile caches are 4488x4488 (BC3, 20 MB each), written through 1122x1122 `R32G32B32A32_UINT` aliases. A Mali phone has no BC formats, so the CPU decodes them: `bc alias sync (Mali decode)` shows one whole cache, 80.6 MB, decoded in 90 to 102 ms, each time any tile is written. Both caches in one frame are the 190 ms, and `vk-replay` is the busiest thread all that time (it computes; it does not wait: 2 to 15 ms of each sync are the wait for the GPU).
- **What changed:** the option **Faster large textures (Mali)** (`DM_VK_MALI_BC_RECTS`, off here until a Mali phone has run it; on in [Biomutant](../01004BA017CD6000/README.md)) decodes only the tiles written. The Adreno engine has always copied only those rectangles, from the same records, in every game. **Not run on a phone.**
- **What is not known:** which kind of write fills the caches. A copy or a draw names its rectangle; a compute shader's store names none, and then the whole cache is still decoded and the option changes nothing. The log line now says it, with the option on or off: `written: 3 rectangles, 3468 blocks`, or `written: no rectangle: vka_tex.c:<line>` with the write's place in the source.

## Open: closes and GPU hangs in players' reports

No cause is proven for either, so nothing was changed.

- **PowerVR BXM-8-256 (12 GB, system driver 25.1@6715691, app 2.1.0 Mali, game 2.0.76, mods and 4 cheats on; report #6474):** SIGSEGV inside the phone's driver (`vulkan.mtk.so+0x149fe0`, fault address 0x592) about 90 s in. The command encoder's last record is number 24, `vkCmdDrawIndexed`: the driver failed on an ordinary draw, so which state it misread is not in the log.
  - In this report **Faster large textures (Mali)** was On. The same phone's other report (#6468) had it Off and ran some four minutes without a close, with wrong colors at 11 fps. That is one run of each, with another resolution scale: not proof, and the option stays off here.
  - Missing: two runs on that phone with no mods or cheats and the same resolution scale, the option On in one and Off in the other.
- **Adreno 650 (Xiaomi M2012K11AG, #92, #4339 and #6286; a Xiaomi 22021211RG, #2126), game 1.0.0, several Turnip builds:** device lost after about three minutes, each time in the frame's main graphics submission (266 to 272 draws). One player says it is the tutorial fight of Goku against Vegeta. No log names the pass or the draw.
  - Missing: a log with `DM_VK_CRUMBS=2`, which names the last draw the GPU reached, and a run with the "older chips" driver (it has Mesa's later fixes for this family).

## Shaders

- **13,769 shaders** (`1,215` compute, `2` geometry, `9,271` pixel, `3,281` vertex) extracted from `ShaderArchive-Global-` and `ShaderArchive-` IoStore archives (`dm/gfx/tools/shader_split.py`, Oodle-compressed).
- All 13,769 shaders translate and pass `spirv-val --target-env vulkan1.3` (`21,634` modules).

## Memory

- `mem_reserve 0xF0000000`, `mem_alias 0xC8000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x1E00000` (30 MB declared in `main.npdm`).
- `nninitStartup` asks for a 62 GB engine region (`dm/tools/ue_region.py` caps it to 2.81 GB inside the alias region).
- `FMallocBinned3` constructor (`main+0x1e169cc`, vtable `0x8624128`, slot 19) is called from **two** sites (`main+0x1db9b10` and `main+0x1dba028`); both calls are cut to `nop` with `OBS_UE_MALLOC` (`dm/tools/ue_malloc.py`, `dm/tools/patch_nso.py`) so Unreal runs on the host malloc zone (`hle_uemalloc.c`).

## Found on this game

- **Multiple `FMallocBinned3` constructor call sites (`dm/tools/ue_malloc.py`, `dm/tools/patch_nso.py`):** this build calls `0x1e169cc` twice during allocator initialization (`0x1db9b10` and `0x1dba028`); cutting both call sites prevents a null-pointer dereference at `main+0x423e0d8` (`addr=0x3090`).
- **Compute texel-buffer writes & async pipelines:** setting `DM_VK_TBUF_GW=1` and `DM_VK_PSO_ASYNC=0` prevents skipped draw calls and missing cel-shaded battle slashes/auras on Android.

## Open

<!-- PEANUTS: Turnip observations for update 2.0.76. -->
- **Dark landscape terrain around arenas:** `DefaultEngine.ini` enables Runtime Virtual Textures (`r.VirtualTextures=True`, `PF_DXT5` / `PF_BC5` pools); the immediate landscape ground plane renders dark/black on both Turnip and Qualcomm drivers while characters, arena geometry, sky and effects render normally. The Vulkan log confirms that the backend already retypes the page-table fragment shader `17eda07e4bac39f8` to write an unsigned integer attachment. On the Odin with 2.0.76 and Turnip T30, Land of the Kais drew the terrain with visible texture in character selection and combat. The `SW_Map007_Landscape.umap` fragment shaders sampled a 512 by 512 integer page table and two 4488 by 4488 tile caches with image data. A visibly affected Android scene remains to be isolated.
