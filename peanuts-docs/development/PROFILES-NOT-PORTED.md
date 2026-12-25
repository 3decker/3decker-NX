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
  have what it uses. Until 1.8.2 only games players asked for were taken: nobody has run any of them on a phone.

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
| Undertale 1.11 | `010080B00AD66000` | It draws with OpenGL ES only. `vka_gl.c` forwards GL calls but has no window to draw into on Android: peanuts-native PR #995 (window and presenter, about 1,070 lines, 9 files) and #1204 (seven more GL calls, 73 lines), both open. With both it played at 30 fps through the Ruins on an AYN Thor; the profile is peanuts-kits PR #105 (open). They would also serve Balatro, DOOM 3 and the other OpenGL games here |
| WWE 2K18 1.04 | `010009800203E000` | NVN, SDK 3.4.0. peanuts-native #2482 (kikamitrsh22, open, a draft). It cannot be prepared without #2480, also open, which changes the rewriter for every game (a jump table form `main` has, and data the game keeps below its stack pointer); its 60 fps mode needs #2496 (code of a variant's own), and #2497 raises the Vulkan command buffer slots for every game |
| FATAL FRAME: Maiden of Black Water | `0100BEB015604000` | No open project has a profile, only nxnative's recorded pipelines (no build IDs, modules or memory layout). A survey of a player's own dump is needed first |
| Tony Hawk's Pro Skater 1 + 2 1.0.3 | `0100CC00102B4000` | 28,097 Unreal shaders inside Oodle-packed cooked files, decoded by the game's own code at Prepare: not checked with this game |
| Harvest Moon: The Winds of Anthos 1.4.3 | `0100EAB0183F4000` | A rewriter change: Prepare stops at `main+0x443b18`, a small thunk that loads its target with `ldp x18, x17, [x17, #0x138]`. It is public in peanuts-native #2011 (open, stiben7, commit `f569644c0`, 12 lines of `patch_nso.py` and a test). `patch_nso.py` is in the rewrite key of every game, so taking it asks everyone to prepare every game again, unless the old file goes to `dm/tools/rewriter_equiv` after the rewrite of the games here is shown to be the same byte for byte: it waits for a version that changes the rewriter anyway. Profiles: that request (base game) and peanuts-kits #172. Memory is tight too: 7.26 of 7.375 GiB of alias region, 134,982 shaders |

Taken for 1.8.0, all marked untested: Yo-kai Watch 4++, Yakuza Kiwami, FIFA 18 (base game only), Minecraft Legends, Splatoon 3,
BOXBOY! + BOXGIRL! and NINJA GAIDEN 3: Razor's Edge; each game's
README.md says from where.

Taken for 1.8.1, marked untested: Minecraft Dungeons 1.17.0.0 (peanuts-kits #77; nxnative's own profile has only run on a Mac).

### Looked at for 1.8.2 (2026-12-24)

peanuts-kits' `dev` at `de5d1dd` had 23 Switch 1 games this app lacks, and nxnative at `39a9369e0` 364. 17 of the first and 19 of the second were taken, all marked untested, with
`tools/profiles/import_profile.py` (`tools/profiles/imported.tsv` lists them). None of them was a game with an open request that day.

Left out of peanuts-kits:

| Game | Title ID | What it needs |
|---|---|---|
| Trails from Zero | `01001920156C2000` | Its DXVK makes two Vulkan devices and destroys the first; `vka_guest.c` keeps only the last one made. Its author used a change that is not published |
| Trails to Azure | `0100FBE015910000` | The same as Trails from Zero |
| Sonic Frontiers | `01004AD014BF0000` | peanuts-native #1679 (open): `unorm_tie_rtne` in `vka_shader.c`, about 30 lines and a test. Without it everything out of direct sun draws black |
| Spyro Reignited Trilogy | `010077B00E046000` | peanuts-native #1311 (open): `movie_eos_last_time` in `hle_movie.c`, 18 lines and a profile key. Without it the title screen stays black. The other two things it needed are here |

Its open pull requests (Skyrim, DREDGE, BioShock and BioShock 2, Resident Evil Revelations, Xenoverse 2 and others) are left until they are merged, but Pikmin 1 (#94), Pikmin 2 (#95) and WarioWare: Move It! (#16), which players asked for.

Left out of nxnative: the profiles with code of their own (`patches.py`), a list of shaders captured at run time, or a key no code here reads; Super Mario Party (`010036B0034E4000`), whose
notes name two host features not described here (compare-and-exchange loops that store first, and the start of the motion sensors), with no board tried; and the rest of the 278 that would
fit, which nobody asked for: a line in `imported.tsv` and one command bring one.

Asked for on 2026-12-25. THEATRHYTHM FINAL BAR LINE (#888), MARVEL vs. CAPCOM Fighting Collection (#890) and Cadence of Hyrule (#893) were taken from nxnative, untested. WarioWare: Move It! (#889) came later from peanuts-kits #16, untested, once the host had the two controller changes it needs (`hle_hid.c`); its microgames for two hands with separate motion cannot be won. JUMP FORCE Deluxe Edition (#802) came for 1.8.3 (below).

Planet of Lana 1.2.3.0 (peanuts-native #2578) and Biomutant (#1610, both open there) were taken later the same day, untested. Biomutant's author calls the build `v0`; its `main` is the
update 1.0.2's (`v131072`), as its README.md says. The split fix it waited for (#2237, landed as #2770) was already here (`ue_pak_footer` in `shader_split.py`).

Newer versions of games already here: nxnative registers a newer build of about 20 (Little Nightmares III 1.2.2, INAZUMA ELEVEN 7.3.0, It Takes Two 1.0.5, Mario Tennis Aces 3.1.1,
NARUTO STORM CONNECTIONS 1.7.1, Brotato 1.1.15.4, Stray 1.6.0, New Pokemon Snap 2.0.1 and others), with no shader tables. None was added. `package` has to be the newest build row
(`check-profiles.sh`), and `Prepare.needsShaderRepair` compares a pack of the package build with the shipped `shader_map.tsv` even when `shader_versions` does not name that version: a
shader the new version dropped would count as missing after every Prepare. A new build row also rewrites the code of everyone on the old version. They need their tables made from a dump, or that
comparison skipped when `shader_versions` lacks the package. OCTOPATH TRAVELER 0 1.0.6 is registered that way already. Until then a player can use Build anyway.

### Looked at for 1.8.3 (2026-12-25)

nxnative at `31ea80c62`, peanuts-kits' `dev` at `de5d1dd` and `main`, peanuts-native's `dev` at `4c2f71a9b`, Polar and Banana Native, with the open pull requests of the first three. Taken, all untested here:

- DAEMON X MACHINA 1.4.2 (#784; peanuts-native #1602), Dragon's Dogma: Dark Arisen 1.0.0 and 1.0.1 (#878; #1235) and JUMP FORCE Deluxe Edition 1.08 (#802; #890). Each author played theirs on Android. JUMP FORCE
  had been left out for nxnative's profile, which needs host changes; #890 keeps the game going with two cuts of its own `main`, now in its `patches.tsv`.
- Mario Strikers: Battle League 1.3.2, with nxnative's reader of its archives (`nlg4_shaders`), SONIC PICO PARK 1.0.1a, SONIC FORCES 1.1.0 (both releases) and, for Switch 2, Sonic Racing: CrossWorlds 2.01. Only run on a Mac.

A folder in nxnative's `dm/games` is not always a profile: about 30 of the games asked for have only a `pso_manifest.tsv.gz` there (pipelines its players recorded), with no build IDs, modules or memory layout.
Sniper Elite 4 (`010007B010FCC000`) and DYNASTY WARRIORS 8 (`0100E9A00CB30000`) are two of them: no open project has a profile.

| Game | Title ID | What it needs |
|---|---|---|
| Sonic Frontiers | `01004AD014BF0000` | As above: peanuts-native #1679 is still open |
| MLB The Show 24 1.0.21 (#833) | `0100E2E01C32E000` | nxnative #3736, closed without merging. The profile uses keys this app reads and the replay here has its vertex formats, but the host lacks three answers it names (`nn::audio::ContainsAudioOutBuffer`, `nn::ec::ShopServiceAccessor` Finalize and Wait, `nn::oe::GetServerEnvironmentType`), and the split has no reader named for its `.fxbnvn` files: not checked. Only run on a Mac |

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

Brought for 1.8.2 from nxnative (MIT), marked untested and never run on Android: Cronos: The New Dawn, FATAL FRAME II: Crimson Butterfly REMAKE (with the two DLSS builder answers it asks
for), DYNASTY WARRIORS: ORIGINS, RAIDOU Remastered, DAVE THE DIVER, Hades II and Harvest Moon: Echoes of Teradea. BananaNative's 12 provisional Switch 2 profiles (`a38deade6`, 2026-12-22)
are nxnative's with the notes cut, and say "Gameplay has yet to be verified here", so the originals were used.

Not taken, by what nxnative's notes name: guest Vulkan (Minecraft, Super Mario Galaxy 2); shader or replay work `s2` was not checked for (Assassin's Creed Shadows, Star Wars Outlaws,
FINAL FANTASY VII REMAKE and REBIRTH, HITMAN, Fallout 4, Resident Evil Village, MONSTER HUNTER STORIES 3, Lies of P, Metroid Prime 4, EA SPORTS FC 26, Yakuza 0, Mina the Hollower); an
alias region of 12 GiB or more (MOUSE: P.I. For Hire, Starsand Island, Yakuza Kiwami). Back to the Dawn has none of these and was not asked for.
