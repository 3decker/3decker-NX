# Profiles other forks have and this app does not

Checked on 2026-12-22 against Cherry Native `cherry-v1.2.0-352` (skoghostz/cherry-native, `s1/dm/games` and `dm/games`) and Banana Native's
`android` branch at `ffe202012` (git.eden-emu.dev/Wick3dPhant0m/BananaNative, `dm/games`). Update this page when one of them lands or a fork adds more.

## Switch 1

None missing: every Switch 1 profile of Cherry Native 1.2.0 and of Banana Native's `android` branch is in `dm/games/` (the 21 listed on 2026-12-19,
Super Mario 3D All-Stars and its two programs among them, came in 1.4.5 and later).

Not counted, for a later decision:
- Banana Native's unmerged branch `ports/dec22-switch1` (`c6b4eef35`, 2026-12-22) adds 43 provisional profiles from nxnative (seedds/nxnative,
  MIT, an iPhone and Mac project). Banana Native keeps them out of its own release list. They have no shader tables, and this app's Switch 1 Prepare
  stopped on a listed profile without `shader_map.tsv` (until `83f6c43fd`): the code is converted and every file is scanned, then the shaders step has no list to compare
  the split with (`PackService.splitMatchesProfile`), and Retry stops there again. They would need the Switch 1 form of the Switch 2 change that
  adopts the split's tables (`6814746d2`, `ShaderLibs.adoptSplitTables`, about 70 lines), then one change per game. Its parts here: the adoption in
  `PackService` before the comparison, also with Try anyway (`780605f6c`); `Pack.libraryProblem`, which else asks for the shaders again at every start (the digest
  baked in the APK is that of a profile with no tables); `ShaderLibs.selection`; `test_android_no_shader_tables.py`; and a Prepare on a phone.
- nxnative itself has about 420 more profiles with a `game.tsv` (most Switch 1, many only for the iPhone and Mac), with no shader tables. Since
  2026-12-24 (`83f6c43fd`, 1.7.3) such a profile takes the dump's own tables at Prepare, so it can be added as it is when the tools and the host here
  have what it uses. Only games players asked for are taken: nobody has run any of them on a phone.

Taken this way on 2026-12-24, all untested (nxnative, MIT): Neon White, Sonic Mania, SHINOBI: Art of Vengeance, Overcooked! 2, Overcooked! Special
Edition, Suika Game, Minecraft: Nintendo Switch Edition, Fire Emblem Warriors: Three Hopes and Another Code: Recollection. What was checked for each:
every `game.tsv` key is one this app reads (`fps_target` was left out of three: it needs nxnative's `unity_fps.py`), the shader files are of a kind
`shader_split.py` reads, and the SDK build's address-region rules match (seven of the nine SDK builds are other profiles' here).

Taken later the same day, also untested: FEZ, Sonic Origins (nxnative PR #3967, open), Shovel Knight: Treasure Trove and Golf Story (the provisional profile of
nxnative issue #1958). Shovel Knight needed the `/glslc_capture/` rows of its 72 run-time shaders: nxnative's first commit of the game (`bf4c0261`) had them,
before `7c21310b` removed every split table from that repository. The same commit range may hold the tables of other games that compile their shaders at run time.

Assassin's Creed: The Rebel Collection's two programs came for 1.8.0 from peanuts-kits #133 and #134, with a reader of `.forge` archives versions 25, 27 and 31
(`dm/gfx/tools/forge.py`). peanuts-native #2035 (a shadow for storage texel buffers, for Qualcomm's own driver) was left out: 255 lines in the
replay of every game, and nobody here has the game to test it with.

Asked for by players and not taken (nxnative's profiles, MIT, at `4ceb4384`):

| Game | Title ID | What it needs |
|---|---|---|
| Yakuza Kiwami 1.01 | `0100C9801FEE6000` | nxnative's reader of SLLZ shaders in PARC archives and in `main` (`parc.py`, 116 lines, and 40 in `shader_split.py`; `5a47ad7e`), and a 36 GiB alias region. peanuts-native PR #3524 runs it at 60 fps on an Adreno 830 |
| NINJA GAIDEN 3: Razor's Edge 1.0.1 | `01002AF014F4C000` | nxnative's Team Ninja `databin` reader (306 of its 1,179 shaders; the others are in `main`) |
| Yo-kai Watch 4 2.2.0 | `010086C00AF7C000` | nxnative's Level-5 HBH1 reader, and its startup interval rule for 60 fps |
| Splatoon 3 12.0.0 | `0100C2500FC20000` | nxnative's "stale floating-point storage at first use" (`d75a2157a`): without it the lobby is blown out and reflections have black blocks. Players now have 12.0.1, which peanuts-kits PR #100 (open) covers. Online play is off |
| Undertale 1.11 | `010080B00AD66000` | It draws with OpenGL ES only. `vka_gl.c` forwards GL calls but has no window to draw into on Android: peanuts-native PR #995 (window and presenter, about 1,070 lines, 9 files) and #1204 (seven more GL calls, 73 lines), both open. With both it played at 30 fps through the Ruins on an AYN Thor; the profile is peanuts-kits PR #105 (open). They would also serve Balatro, DOOM 3 and the other OpenGL games here |
| WWE 2K18 1.04 | `010009800203E000` | NVN, SDK 3.4.0. peanuts-native #2482 (kikamitrsh22, open, a draft). It cannot be prepared without #2480, also open, which changes the rewriter for every game (a jump table form `main` has, and data the game keeps below its stack pointer); its 60 fps mode needs #2496 (code of a variant's own), and #2497 raises the Vulkan command buffer slots for every game |
| FATAL FRAME: Maiden of Black Water | `0100BEB015604000` | No open project has a profile, only nxnative's recorded pipelines (no build IDs, modules or memory layout). A survey of a player's own dump is needed first |
| Tony Hawk's Pro Skater 1 + 2 1.0.3 | `0100CC00102B4000` | 28,097 Unreal shaders inside Oodle-packed cooked files, decoded by the game's own code at Prepare: not checked with this game |
| Minecraft Legends 1.18.19068.0 (v720896) | `01007C6012CC8000` | Android host work. The material reader is here (`ssr_renderdragon.py`). A port by others on Android (version 1.17.31676.0) also needed a larger alias region (out of memory after 77 s with nxnative's 4.375 GB), local sockets for its network thread, and supervisor calls kept off the game's small stacks: none was checked here |

BOXBOY! + BOXGIRL! (`010018300D006000`, nxnative PR #3611) is an open pull request there.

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
