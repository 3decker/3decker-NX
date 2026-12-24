# Profiles other forks have and this app does not

Checked on 2026-12-22 against Cherry Native `cherry-v1.2.0-352` (skoghostz/cherry-native, `s1/dm/games` and `dm/games`) and Banana Native's
`android` branch at `ffe202012` (git.eden-emu.dev/Wick3dPhant0m/BananaNative, `dm/games`). Update this page when one of them lands or a fork adds more.

## Switch 1

None missing: every Switch 1 profile of Cherry Native 1.2.0 and of Banana Native's `android` branch is in `dm/games/` (the 21 listed on 2026-12-19,
Super Mario 3D All-Stars and its two programs among them, came in 1.4.5 and later).

Not counted, for a later decision:
- Banana Native's unmerged branch `ports/dec22-switch1` (`c6b4eef35`, 2026-12-22) adds 43 provisional profiles from nxnative (seedds/nxnative,
  MIT, an iPhone and Mac project). Banana Native keeps them out of its own release list. They have no shader tables, and this app's Switch 1 Prepare
  stops on a listed profile without `shader_map.tsv`: the code is converted and every file is scanned, then the shaders step has no list to compare
  the split with (`PackService.splitMatchesProfile`), and Retry stops there again. They would need the Switch 1 form of the Switch 2 change that
  adopts the split's tables (`6814746d2`, `ShaderLibs.adoptSplitTables`, about 70 lines), then one change per game. Its parts here: the adoption in
  `PackService` before the comparison, also with Try anyway (`780605f6c`); `Pack.libraryProblem`, which else asks for the shaders again at every start (the digest
  baked in the APK is that of a profile with no tables); `ShaderLibs.selection`; `test_android_no_shader_tables.py`; and a Prepare on a phone.
- nxnative itself has about 420 more profiles with a `game.tsv` (most Switch 1, many only for the iPhone and Mac), with no shader tables: the same need.

Asked for by players, looked at on 2026-12-24 (nxnative's profiles, MIT; shader tables under a usable licence were not found in the public forks searched):

| Game | Title ID | What it needs |
|---|---|---|
| Neon White 1.0.2 (v131072) | `0100B9201406A000` | The adoption above. The split has the Shader type tree of Unity 2020.3 and the host has `stdalloc_cap` and `depth_mode`. 53,606 shaders on the Mac |
| Minecraft Legends 1.18.19068.0 (v720896) | `01007C6012CC8000` | The adoption above, and Android host work. The material reader is here (`ssr_renderdragon.py`). A port by others on Android (version 1.17.31676.0) also needed a larger alias region (out of memory after 77 s with nxnative's 4.375 GB), local sockets for its network thread, and supervisor calls kept off the game's small stacks: none was checked here |

## Switch 2 (`s2/dm/games`)

Each needs an engine change in `s2/` first, so none is imported yet. The engine change lands on its own, then the profile, marked untested.

| Game | Title ID | Where | What it needs | Size |
|---|---|---|---|---|
| Xenoblade Chronicles X: DE, NS2 Edition | `0400453019AA8001` | Cherry (Mac), Banana (playable on an Adreno 830) | 1. `MountRom` with the program's own index: the game mounts `stso.ard` as `romo:` with index 1, and `hle_fs.c` `h_fs_MountRomIdx` fails without `DM_ROMFS_PROGRAM_1`. 2. The Switch 2's order inside a GOB per device: the game makes its device with flag `0x10000` and keeps the Tegra X1's order; `s2` sets the order for the whole game (`hle_nvn.c`, `nvn_gob_switch2 = dm_sdk_ounce()`), so its textures would come out as scrambled 4x4 blocks. 3. The CPU read-back of small block-linear targets (overexposed picture). Profile side: Banana's 64 GB alias (`mem_alias 0x1000000000`, `mem_reserve 0x1028000000`), which holds Monolith's 60 GB region without cuts. Optional: `acquire_wait`, `window_row`, `fps_vmode` and its `patches.py` gates (OBS 42 and 43, beyond `s2`'s `OBS_MAX`) | 1 is a few lines; 2 and 3 are medium (texture and read-back paths, from Banana, MIT) |
| Xenoblade Chronicles 3, NS2 Edition | `040074F013262001` | Cherry (Mac), Banana (bring-up on an Adreno 830) | `dlss_input_range`: `s2`'s `nvnDlssNetworkBuilderGetOptimalSettings` gives one size (min = max), and Banana measured that the game then never runs DLSS and the 3D world stays black. Also `xfb_gs` (particles drawn from transform feedback), `place_part_mb` and `low_ram_addr_noplace` (12 GB phones), `tiled_wb_target` (save thumbnails), the 64 GB alias and `languages` (the game crashes on en-US without it; `s2` has the key) | `dlss_input_range` is small (the range in `hle_nvn.c` plus one key); the rest is medium to large |
| Xenoblade Chronicles: DE, NS2 Edition | `0400FF500E34A001` | Cherry only (Mac) | The 64 GB alias (not tried on any phone), the split's `DMPA` model packages (14 shaders of the opening, `shader_split.py`), and whether its DLSS needs the range above. No Android run in any fork | small to medium, unproven |
| Xenoblade Chronicles 2, NS2 Edition | `0400E95004038001` | Cherry only (Mac) | Two 60 GB containers: more than a 64 GB alias holds. It needs Cherry's `OBS_MONOLITH_REGION` gate (`dm/tools/monolith_region.py`, 9.6 KB, its hook in `patch_nso.py` and `hle_svc.c` "Monolith's 60 GB allocator", about 50 lines) or a 128 GB alias, never tried on Android. No Android run in any fork | medium |
| DELTARUNE | `0400303021AAC000` | Cherry only (Mac) | GameMaker draws with desktop OpenGL through EGL. The only GL layer in any fork is the Mac's (`dm/gfx/gl/hle_gl.m`, 162 KB, on Metal); Cherry lists the game for Android but has no Android GL path. It needs a GL layer on Vulkan for Android | very large |
| The Duskbloods Network Test | `0400D1D02399A000` | Cherry, Banana (bring-up) | The in-host online services (Banana's `dm/host/online`: `online.c`, `online_grpc.c`, `online_http.c`, about 43 KB), the `nnssl` hooks in `hle_net.c`, the delivery cache seed (`bcat_seed`) and the `online_hosts` key with Prepare packing `online_http.tsv`. The game says "Online connection is required" without them. It is a time-limited test build | large, low value |
| ELDEN RING Tarnished Edition | `0400F5802371E000` | Cherry (Mac, plus Elden Native's Android settings), Banana (bring-up on an Adreno 830, with shader tables) | `dlss_input_range` (as Xenoblade Chronicles 3), the NVN texture storage classes (`s2` answers `nvnTextureGetStorageClass` with 0; nxnative fixed two out-of-memory crashes at boot and at world load with them), and the domain shader storage table (`DMSH_C0_SSBO_DS`, not in `s2`). Its 5 `KRAK` shader archives need the game's Oodle decoder at Prepare: `s2` has an `OodleService`, not checked with this game. Optional: Cherry's `elden_patch.h` (8 KB, output and scene resolution, 60 fps timing), `vka_er_foliage.h`, `vka_er_haze.h`, `vrs_passes` | large |
| Mewgenics | `04009B802881A000` | Banana (played at 60 fps on an AYN Thor) | It draws with Vulkan itself (SDL3's GPU layer): the guest Vulkan pass-through (`vka_guest.c`), which `s2` does not have, and the `guest_vk`, `touch_mouse` and `touch_panel` keys | large |

`dlss_input_range` is the smallest change that unblocks two of them (Xenoblade Chronicles 3 and ELDEN RING). Banana Native's unmerged branch
`ports/dec22-switch2` (`d1b99f3e8`, 2026-12-22) has 12 more provisional Switch 2 profiles from nxnative, not checked here.
