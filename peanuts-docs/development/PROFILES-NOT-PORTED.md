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
| Undertale 1.11 | `010080B00AD66000` | Taken on 2026-12-28, untested here: see "OpenGL games" below |
| WWE 2K18 1.04 | `010009800203E000` | Here since 2.1.4, untested, at the game's 30 fps (peanuts-native #2482, kikamitrsh22). Its 60 fps mode is not: it needs #2496 (code of a variant's own), and its author saw it stay on a loading screen |
| FATAL FRAME: Maiden of Black Water | `0100BEB015604000` | No open project has a profile, only nxnative's recorded pipelines (no build IDs, modules or memory layout). A survey of a player's own dump is needed first |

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
| Sonic Frontiers | `01004AD014BF0000` | peanuts-native #1679 (open): `unorm_tie_rtne` in `vka_shader.c`, about 30 lines and a test. Without it everything out of direct sun draws black |
| Spyro Reignited Trilogy | `010077B00E046000` | peanuts-native #1311 (open): `movie_eos_last_time` in `hle_movie.c`, 18 lines and a profile key. Without it the title screen stays black. The other two things it needed are here |

Its open pull requests (Skyrim, DREDGE, BioShock and BioShock 2, Resident Evil Revelations, Xenoverse 2 and others) are left until they are merged, but Pikmin 1 (#94), Pikmin 2 (#95) and WarioWare: Move It! (#16), which players asked for.

Left out of nxnative: the profiles with code of their own (`patches.py`), a list of shaders captured at run time, or a key no code here reads; Super Mario Party (`010036B0034E4000`), whose
notes name two host features not described here (compare-and-exchange loops that store first, and the start of the motion sensors), with no board tried; and the rest of the 278 that would
fit, which nobody asked for: a line in `imported.tsv` and one command bring one.

Asked for on 2026-12-25. THEATRHYTHM FINAL BAR LINE (#888), MARVEL vs. CAPCOM Fighting Collection (#890) and Cadence of Hyrule (#893) were taken from nxnative, untested. WarioWare: Move It! (#889) came later from peanuts-kits #16, untested, once the host had the two controller changes it needs (`hle_hid.c`); its microgames for two hands with separate motion cannot be won. JUMP FORCE Deluxe Edition (#802) came for 1.8.3 (below).

Planet of Lana 1.2.3.0 (peanuts-native #2578) and Biomutant (#1610, both open there) were taken later the same day, untested. Biomutant's author calls the build `v0`; its `main` is the
update 1.0.2's (`v131072`), as its README.md says. The split fix it waited for (#2237, landed as #2770) was already here (`ue_pak_footer` in `shader_split.py`).

Newer versions of games already here: 25 were added on 2026-12-27, from nxnative (b69bc8a6) and nx2android's `nxnative/` folder (edb8b502), none run here. What had kept them out was solved in the app:

- A new `build` row no longer makes the code of everyone on the older version stale (`pack_android.py` `rows_since`, `RewriteKey.rowsSince`).
- A version that `shader_versions` leaves out takes the shader tables of its own dump on the phone (`ShaderLibs.adoptSplitTables`), and its library counts as current (`Pack.fromDumpTables`).
- GOD EATER 3 `v720896`, Immortals Fenyx Rising `v720896` and Kirby's Dream Buffet `v65536` needed no row: their modules are those of our `v0` row, and a dump is matched by its build IDs (`DumpLayout.versionWith`).
- `RuntimeShaderMap` compares a pack with the shipped map only when it is of a version the map was made from.

Left out, as one profile cannot hold both versions safely:

| Game | Title ID | Version | Why |
|---|---|---|---|
| The Binding of Isaac: Afterbirth+ | `010021C000B6A000` | 1.7.17 | It compiles its shaders at run time: the map lists the older version's captures, no split finds the new ones, and SDK 21 needs one more answer from the host |
| Xenoblade Chronicles: Definitive Edition | `0100FF500E34A000` | 2.0.0 | The cut that stops 1.1.2's lock crash has no known place in 2.0.0 |
| Mortal Kombat 1 | `01006560184E6000` | 1.29.0 | nx2android registers it as `v1`, which is no update number |
| Pokopia (Switch 2) | `0400A3A01EE4C000` | 3.0.0 | A selected shader set: its tables would have to change for the players of the version that works |

### Looked at for 1.8.3 (2026-12-25)

nxnative at `31ea80c62`, peanuts-kits' `dev` at `de5d1dd` and `main`, peanuts-native's `dev` at `4c2f71a9b`, Polar and Banana Native, with the open pull requests of the first three. Taken, all untested here:

- DAEMON X MACHINA 1.4.2 (#784; peanuts-native #1602), Dragon's Dogma: Dark Arisen 1.0.0 and 1.0.1 (#878; #1235) and JUMP FORCE Deluxe Edition 1.08 (#802; #890). Each author played theirs on Android. JUMP FORCE
  had been left out for nxnative's profile, which needs host changes; #890 keeps the game going with two cuts of its own `main`, now in its `patches.tsv`.
- Mario Strikers: Battle League 1.3.2, with nxnative's reader of its archives (`nlg4_shaders`), SONIC PICO PARK 1.0.1a, SONIC FORCES 1.1.0 (both releases) and, for Switch 2, Sonic Racing: CrossWorlds 2.01. Only run on a Mac.

A folder in nxnative's `dm/games` is not always a profile: about 30 of the games asked for have only a `pso_manifest.tsv.gz` there (pipelines its players recorded), with no build IDs, modules or memory layout.
Sniper Elite 4 (`010007B010FCC000`) and DYNASTY WARRIORS 8 (`0100E9A00CB30000`) were two of them; both came in later from other projects.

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
| DELTARUNE | `0400303021AAC000` | Cherry only (Mac) | GameMaker draws with desktop OpenGL through EGL. This app now has a window for OpenGL games on Switch 1; the Switch 2 side has no OpenGL layer | large |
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

## 2026-12-27

Every project of the list was looked at again. 82 Switch 1 profiles came from nxnative `b69bc8a6` (imported.tsv has them), untested; three of them with their shader reader (Splintered Fate, Darksiders Warmastered
Edition, SnowRunner; Cricket 24's shaders are read by `bigant_shaders`, made here for Tiebreak). What was checked for each, on a PC only: the importer reads
every `game.tsv` key; the entries of nxnative's reference pages that its README links to are in `peanuts-docs/reference` too (so the readers and services it needs are here); most use an
SDK build that another profile here uses. The exceptions are Rune Factory 4 Special, EA SPORTS FC 25, NINJA GAIDEN Σ2 and Nintendo World Championships: NES Edition.

Not taken from nxnative, Switch 1:

- Shaders the game compiles at start-up, with no `/glslc_capture/` rows in the profile (the Shovel Knight case above): the twelve ACA NEOGEO games, Atari 50, Tetris Forever, Cave Story+, Arcade
  Archives TETRIS THE GRAND MASTER 2 PLUS.
- `patches.py` or a reader's own table, which need a person: GRIME II, WRC Generations - The FIA WRC Official Game, The Elder Scrolls V: Skyrim, Wargroove, JoJo's Bizarre Adventure: All-Star Battle R, Super Mario Bros. 35, Hitman: Absolution, Crysis 2 Remastered, Valkyria Chronicles 4, NARUTO SHIPPUDEN: Ultimate Ninja STORM 3 Full Burst, DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH, Undertale, FINAL FANTASY VII, Xenoblade Chronicles 2: Torna - The Golden Country, Crysis 3 Remastered, Romancing SaGa 3, 0100D0B01C4F4002, Nintendo Switch Sports, GRID Autosport, Beyond Good & Evil - 20th Anniversary Edition, Crysis Remastered, Uncharted Waters IV with Power-Up Kit HD Version, Teenage Mutant Ninja Turtles: Shredder's Revenge.
- OpenGL games (`gl_capture.tsv`): see "OpenGL games" below.
- Atelier Lydie & Suelle DX: it needs a cut of nxnative's `dm/tools/engine_patches.py`, or the second start hangs.
- A shader reader that may be missing here (the entry of nxnative's `docs/reference/shaders.md`, found by comparing the pages' titles, so look in `shader_readers.py` first: a reader made
  apart can do the same, as with Cricket 24 and the Telltale archives):
  - Ken Follett's The Pillars of the Earth (`010000C013C42000`): glsl-embedded-in-lua-scripts
  - Ring Fit Adventure (`01002FF008C24000`): nvn1-primitive-drawer-and-font-programs
  - ACE COMBAT 7: SKIES UNKNOWN DELUXE EDITION (cartridge) (`010039301B7E0000`): a-query-only-texture-slot-with-no-other-instruction-gets-a-2d-binding
  - CrossCode (`01003D90058FC000`): kha--kinc-nvn-shaders-in-haxe-serialized-strings
  - DOOM (2016) (`0100416004C00000`): a-udp-socket-with-sock_nonblock-in-its-type-is-refused-offline, id-tech-glslc-programs-in-res-archives, subword-stores-into-halfword-aligned-storage-buffers
  - Clubhouse Games: 51 Worldwide Classics (`010047700D540000`): swipes-across-the-pictures-edge, a-controller-applet-that-does-not-take-handheld, maxwell-jump-tables-bounded-by-a-register, raw-global-memory-writes-in-another-shader-function
  - Sonic Frontiers (`01004AD014BF0000`): shaders-in-hedgehog-engine-2s-pacx-403-archives
  - LEGO Harry Potter Collection (`010052A00B5D2000`): tt-games--double-eleven-datnx-gameplay-shaders-are-missing, depth-mode-reset-across-nvndeviceinitialize, uncompressed-pkdswitch-members (taken 2027-01-01, the depth mode not checked)
  - Assassin's Creed The Ezio Collection (`0100670014482000`): a-program-of-a-multi-program-game-mounts-the-wrong-dlc, multi-program-applications-oeexecuteprogram, control-sections-and-code-areas-in-scimitar--anvil-forge-archives (taken 2026-12-28)
  - Super Mega Baseball 3 (`010067300E024000`): compute-writes-to-buffer-backed-linear-images-and-b2tq-snapshots, metalhead-phyreengine-mt--mtindex-shader-archives
  - Unrailed 2: Back on Track (`01006D00241E6000`): three-component-textures-rgb8--rgb16--rgb32, nvn-shader-caches-in-godot-4-resource-packs
  - Monster Boy and the Cursed Kingdom (`01006F7001D10000`): paired-nvn-stages-in-glslcobj-files
  - No More Heroes 2: Desperate Struggle (`010071400F204000`): separate-handle-returns-on-arm32, arm32-shift-accumulation-and-interleaved-triples, vfs3-archives-with-64-bit-file-offsets
  - WORLD OF FINAL FANTASY MAXIMA (`010072000BD32000`): a-conditional-compare-guarding-a-jump-table, gx-shader-packages-in-gdat-archives
  - Cars 3: Driven to Win (`0100744001588000`): large-nvncommandbufferupdateuniformbuffer-calls-split-to-min_command_size, nvncommandbufferfencesync-and-nvncommandbufferwaitsync-belong-in-control-memory, avalanche-octane-indexed-zip-shader-archives-shaderszip
  - Ace Angler: Fishing Spirits (`01007C50132C8000`): unity-asset-bundles-inside-cri-cpk-archives
  - Oceanhorn: Monster of Uncharted Seas (`01007D7001D0E000`): cornfox-vfs2-archives
  - Guacamelee! 2 (`01007E100456C000`): drinkboxs-shaders-container
  - Wolfenstein II: The New Colossus (`01009040091E0000`): streamed-textures-kept-stale-in-sampled-descriptor-pools, id-tech-render-programs-in-idcl-archives, passthrough-geometry-kernels-that-read-clip-z
  - World War Z (`010099F013898000`): saber-visibility-tests-race-compaction, numeric-ipv4-host-entries-offline, sabers-shader-caches-in-padded-zip-archives
  - MLB The Show 26 (`0100AA7024094000`): audioout-buffer-ownership, audioout-format-queries-during-open, packed-unsigned-1010102-vertex-input, multiple-driver-arrays-in-one-argument-buffer, unused-driver-array-sampler-combinations
  - Wargroove 2 (`0100AD401A2F0000`): the-aac-output-capacity-and-the-decoded-frame, halley-asset-packs
  - Frostpunk (`0100B1C0249B4000`): separate-sampler-bindings-per-stage, a-direct-texture-instruction-reads-a-sampler-table-word, shader-files-in-liquid-engine-archives
  - Pokkén Tournament DX (`0100B3F000BE2000`): glslc-outputs-in-bandai-namco-drp-archives
  - Owlboy (`0100BC2004FF4000`): length-prefixed-zlib-xnb-files
  - Space Marshals 2 (`0100BDA014578000`): opengl-etc2eac-compressed-textures-gl_max_elements_-and-glistexture, pixelbite-crab-bar-spir-v-archives-helper-opname-stripping-and-duplicate-stage-inputs
  - Ni no Kuni II: Revenant Kingdom PRINCE’S EDITION (`0100BE7013E06000`): level-5-vfs3-shader-archives
  - GO VACATION (`0100C1800A9B6000`): sdk-3-moviedecodergetoutputbuffer-ignores-buffercapacity, bandai-namco-sector-aligned-dat-archives
  - Plants vs. Zombies: Battle for Neighborville (`0100C56010FD8000`): recording-missing-shader-keys-stalled-replay, split-exclusive-windows-across-an-unconditional-branch, maxwell-pixel-coverage-mask
  - XCOM 2 Collection (`0100D0B00FB74000`): a-program-introduced-by-an-nsp-update-has-no-base-nca, open-users-handed-over-between-programs, unreal-engine-3-shaders-in-a-shared-buffer (taken 2026-12-28)
  - Pinball FX (`0100DA70186D4000`): unreal-engine-dlc-shader-code-archives
  - Tactics Ogre: Reborn (`0100E12013C1A000`): glslc-outputs-in-a-bl-shader-archive
  - ACE COMBAT 7: SKIES UNKNOWN DELUXE EDITION (`0100E3401D660000`): a-query-only-texture-slot-with-no-other-instruction-gets-a-2d-binding, standalone-glslc-outputs-inside-unreal-paks, unreal-inline-shader-scan-stalls-on-large-pak-entries
  - No More Heroes (`0100F0400F202000`): vfs3-archives-with-64-bit-file-offsets
  - Darksiders III (`0100F8F014190000`): oodle-compressed-shader-archives-inside-unreal-paks
- A host service or rule this app does not have:
  - Fitness Boxing 2: Rhythm & Exercise (`0100073011382000`): unity-releases-cached-renderers-before-their-culling-jobs-finish
  - Pokémon Friends (`010008C01E742000`): the-heap-checks-1-gb-pool-picked-a-games-low-graphics, an-account-asynccontext-needs-its-sdk-constructor, an-add-on-content-mount-name-used-again-after-unmount, touch-samples-on-a-4-ms-grid-with-a-history
  - The Expanse: A Telltale Series - Deluxe Edition (`01001DD020796000`): black-shapes-on-sprites-when-unreals-gpu-work-runs-late
  - Summer Pockets REFLECTION BLUE (`0100273013ECA000`): output-format-includes-frame-rate, writetexels-into-a-linear-texture-dropped-the-write, single-stage-programs-bound-with-every-graphics-bit, module-initializers-run-dependencies-first, zero-timeout-waits-are-polls
  - PAYDAY 2 (`0100274004052000`): the-macs-alias-region-is-the-switchs-64-gb
  - ACA NEOGEO THE KING OF FIGHTERS '99 (`0100583001DCA000`): sdk-1-the-renderer-is-the-audrenu-service (taken 2026-12-28)
  - Bluey's Happy Snaps (`01005970258FE000`): unreals-allocator-constructor-publishes-its-object
  - Child of Light Ultimate Edition + Valiant Hearts: The Great War (`01006C70146A2000`): multi-program-applications-oeexecuteprogram (taken 2026-12-28)
  - Stella of The End (`01007200201C8000`): output-format-includes-frame-rate, writetexels-into-a-linear-texture-dropped-the-write, single-stage-programs-bound-with-every-graphics-bit, module-initializers-run-dependencies-first
  - Boomerang Fu (`010081A00EE62000`): the-heap-checks-1-gb-pool-picked-a-games-low-graphics
  - ACA NEOGEO METAL SLUG 2 (`010086300486E000`): sdk-1-the-renderer-is-the-audrenu-service (taken 2026-12-28)
  - DOOM + DOOM II (`01008CB01E52E000`): an-opengl-capture-finds-no-shaders-in-a-game-that-boots-with-nvn
  - ACA NEOGEO METAL SLUG X (`01008FD004DB6000`): sdk-1-the-renderer-is-the-audrenu-service (taken 2026-12-28)
  - Kingdom Hearts HD 1.5 + 2.5 ReMIX (`010090C022978000`): a-shader-capture-cannot-mount-the-launchers-romfs, vulkan-triangle-fans
  - Night in the Woods (`0100921006A04000`): unwind-header-with-no-search-table
  - Borderlands 2: Game of the Year Edition (`010096F00FF22000`): scripted-input-can-confirm-a-class-while-the-game-is-paused
  - DRAGON QUEST MONSTERS: The Dark Prince (`0100A77018EA0000`): suspending-a-thread-waiting-for-an-applet-notification
  - CHRONO CROSS: THE RADICAL DREAMERS EDITION (`0100AC20128AC000`): fullscreen-program-hand-over-leaves-the-window-covered-on-the-mac, multi-program-applications-oeexecuteprogram (taken 2026-12-28)
  - Shantae: Risky's Revenge - Director's Cut (`0100ADA012370000`): avc-input-slots-let-an-interleaved-stream-reach-its-audio
  - Chained Beasts (`0100B04026946000`): posix-close-fcntl-read-write-on-host-sockets-and-offline-linux-errno
  - ACA NEOGEO THE KING OF FIGHTERS 2000 (`0100B97002B44000`): sdk-1-the-renderer-is-the-audrenu-service (taken 2026-12-28)
  - Transistor (`0100BE500BEA2000`): tight-clock-polling-spin-loops-without-yields
  - Baten Kaitos I & II HD Remaster (`0100C07018CA6000`): multi-program-applications-oeexecuteprogram (taken 2026-12-28)
  - Dungeons 4 - Nintendo Switch™ Edition (`0100F7901971C000`): unframed-pointer-tail-calls-followed-by-compiler-padding

Other forks: SwitchUNative (MIT) has Sniper Elite 4, The Elder Scrolls V: Skyrim, My Little Puppy, Kingdom Come: Deliverance, Undertale, DELTARUNE, DREDGE and The Wolf Among Us; droidplay-core
(MIT) Street Fighter 30th Anniversary Collection, Skyrim, Assassin's Creed The Ezio Collection and Frostpunk; nx2android (its `nxnative/` folder, MIT) FIFA 21, Project DIVA Mega Mix, Yu-Gi-Oh! Legacy
of the Duelist, Ultimate Custom Night, FNAF Sister Location, LEGO Harry Potter Collection, Webbed, Football Manager 2024 Touch, Freddy Fazbear's Pizzeria Simulator, The Great Ace Attorney
Chronicles and Layton's Mystery Journey.

## Later on 2026-12-27 (branch of 1.9.1)

Every project was fetched again (nxnative `783a8ad`, Peanuts Native, peanuts-kits, Cherry 1.2.1, Polar, SwitchUNative and their open pull requests). Profiles were added with `import_profile.py`, all untested here
(`tools/profiles/imported.tsv`, rows dated 2026-12-27 after the first batch): from nxnative, peanuts-kits, open pull requests of Peanuts Native, Polar and SwitchUNative. Taken only when every `game.tsv` key,
shader label and SDK build is one this app already has and the profile's notes name no fix this app lacks. Five games already here take one more version too.

Looked at and left out, each with what it needs:

| Game | What it needs |
|---|---|
| Sonic Frontiers, Spyro Reignited Trilogy | peanuts-native #1679 (shader rounding) and #1311 (movie end of stream) |
| Portal Knights, Disgaea 4 Complete+ | peanuts-native #3175-3177 and #3808 (audio on SDK 7) |
| Gabby's Dollhouse, Umamusume: Pretty Derby Party Dash | a movie change for every game (#3008); a local play history key without a co-op node |
| LEGO Marvel Super Heroes 2, ABZU, Sunseed Island | changes of `ttdat.py`, `ue_cvar.py` and `hle_movie.c` (peanuts-native #2358, #2004, #2002) |
| Teenage Mutant Ninja Turtles: Shredder's Revenge, Valkyria Chronicles 4, GTA San Andreas | new shader readers |
| Harvest Moon: The Winds of Anthos, MLB The Show 26 | the changes their authors' builds carry (rewriter; audio and graphics) |
| Sniper Elite 4, The Plucky Squire | `DM_` switches no code here reads |
| METAL GEAR SOLID 4 (collection) | the `programs` key: one profile for two programs |
| The Smurfs: Mission Vileaf | see "OpenGL games" below (taken) |
| Atelier Lydie & Suelle (both) | host features and a cut of nxnative's `engine_patches.py`, as before |
| ACA NEOGEO, Cave Story+, Atari 50, Tetris Forever | shaders compiled at run time with no captured rows |
| Hellboy Web of Wyrd | its author's runs never worked (a damaged dump) |

Versions seen and not taken: Xenoblade Chronicles 2 3.0.1 and Mario Kart World 1.9.0 (the profile has patches and rows keyed by build), Xenoblade Chronicles: DE 2.0.0, Isaac 1.7.17 and Pokopia 3.0.0 (as above).

## 1.9.2 (2026-12-27)

The 420 title IDs and 21 newer versions found by a comparison of every branch, fork and open pull request of the other projects. Taken with `import_profile.py`, all untested here: 53 games and a newer
version of 7 we had (Alba, Crisis Core, Dragon Quest Monsters, Factorio, Final Fantasy Resonance, GOD EATER 3 and METAL GEAR SOLID 4). The importer now also reads nx2android's `nxnative/` folder and forks.
Games already explained above are not repeated. Spyro, Sonic, World War Z and Sniper Elite 4 were left to other work.

Versions left out:

- Absolum 1.2.1 and 1.23: the new builds load another module list.
- BioShock Remastered 1.0.3: another SDK build, and its author changed the memory and file layout for it. (In since 2.0.1, untested: the host now grants the heap the game asks for without its `mem_used`.)
- Diablo II: Resurrected 1.0.35: the two offline cuts in `patches.tsv` have no place in the new build.
- LOLLIPOP CHAINSAW RePOP 1.21.1: another memory layout.
- Ocarina of Time 1.1.3 and Tears of the Kingdom 1.5.0: this folder's patches are by build.
- Mario Kart World, Pokopia, Isaac and the three Xenoblade versions: as above.

New games left out, by what each needs:

- Their notes name a fix or reader this app does not have (35): Art of Balance (`01008EC006BE2000`): building-metalfx-with-an-older-sdk, shn-resources-and-embedded-shader-objects; Assassin's Creed Shadows (`04008150213A2000`): bindless-pool-table-scaling-op_multi_draw-range-prescan-tessellation-scratch-reuse-and-gmem_discover-caching, submission-scoped-registration-floor-image-pool-patch-log-replay-and-incremental-image-preparation, ubisoft-anvils-frameratetarget-and-low-fps-mode-flag, ...; Atelier Lydie & Suelle: The Alchemists and the Mysterious Paintings DX (`01001A5014220000`): a-present-interval-that-is-the-games-only-limit-in-display-mode; Ben 10: Power Trip (`01009CD00E3AA000`): a-crop-that-is-not-169-fitted-at-its-own-shape-android, a-render-size-the-game-fixes-for-both-of-the-consoles-modes; COTTON Fantasy (`0100F67016E1E000`): precompiled-glslc-outputs-in-zlib-streams-in-main; Demon Throttle (`01001DA015650000`): a-gl-title-presents-at-the-panels-rate-and-runs-twice-as-fast-as-it-was-made, on-android-a-gl-title-draws-into-the-launchers-window-the-gl-layer-presents-it; Dragon’s Dogma 2: Dark Arisen (`0400BB80271AE000`): multi-queue-frame-regression-nvn2-push-constant-argument-patching-gmem_map-skip-and-busy-gpu-pass-splits, float-blend-clamp-nvncommandbuffersetfloatblendclamp; EA SPORTS FC 27 (`0400CE0025D42000`): mipmap-copy-chains-computeslot-argument-patching-and-wide-mrt-pass-splits, buffer-textures-over-unmapped-pages-of-a-sparse-virtual-pool, ampere-brx--brxu-tracking-across-gpr-and-uniform-destination-registers; FINAL FANTASY VII REBIRTH (`04008BE0262BC000`): mid-submission-gmem_map-rebuilds-during-level-streaming, single-tenant-recycled-placement-heaps-triggered-mid-pass-alias-flushes, raw-global-memory-16384-entries-and-pool_held_impl-prefix-max-bound, ...; FINAL FANTASY VII REMAKE INTERGRADE (`040093D0233B0000`): extended-swap-interval-with-a-120-hz-base-clock, deferred-order_primitives-barriers-across-render-passes, compute-loops-that-outlive-the-process, ...; Fallout 4 Anniversary Edition (`0400B7A02454A000`): texture-copy-views-honor-format-overrides, creation-engine-fxp-shaders-in-bsa-archives; Five Nights at Freddy's (`0100B6200D8D2000`): desktop-opengl-45-over-egl-with-nvn-interop-android, default-display-resolution-change-event-stays-signalled-after-a-mode-switch; HITMAN World of Assassination (`04006CC0223D2000`): a-present-interval-that-is-the-games-only-limit-in-display-mode, device-debug-labels, socket-allocator-result-at-startup, ...; Indiana Jones and the Great Circle (`0400C11023B5A000`): resolution-family-tex_upgrade-migration-res_bytes-heap-dedup-and-cpu_uncached-gpu-only-texture-residencywriteback, float-blend-clamp-nvncommandbuffersetfloatblendclamp, nvn2-acceleration-structure-relocation-extended-api-stubs-and-pooled-rt-fault-buffers, ...; LUNARiA -Virtualized Moonchild- (`010020901D47E000`): guest-constructors-run-before-the-sdk-initializes-its-streams; Lies of P: Complete Edition (`0400F0E024D46000`): texture-only-ordinary-pools-in-gmem_map-and-unbounded-hoisted-geometry-scratch, sub-32-bit-integer-buffer-textures-read-through-wrapped-1d-pools, unsupported-ray-tracing-modules-in-full-shader-builds; MONSTER HUNTER STORIES 3: TWISTED REFLECTION (`0400D1E0237CC000`): float-blend-clamp-nvncommandbuffersetfloatblendclamp, indirect-vertex-streams-bound-over-sparse-virtual-pools-with-unmapped-tails, task-mesh-or-geometry-mesh-shader-triggering-tex_upgrade-mid-pass, ...; Metroid Prime 4: Beyond – Nintendo Switch 2 Edition (`040019A01E2F2001`): sibling-program-romfs-shaders-in-two-program-switch-2-editions, roulibr-networks-without-the-ndve-wrapper, the-ndve-movie-network-by-the-host; Mina the Hollower – Nintendo Switch 2 Edition (`0400DCD01F306000`): extended-swap-interval-with-a-120-hz-base-clock, the-macs-alias-region-is-the-switchs-64-gb, nvn-stages-in-ycd-packs; Minecraft: Nintendo Switch 2 Edition (`04008A90274EC000`): renderdragons-unsigned-bone-indices, vulkan-13-dynamic-rendering-synchronization2-and-copy_commands2; NARUTO SHIPPUDEN: Ultimate Ninja STORM TRILOGY (`0100EC800800C000`): a-shorter-mip-chain-samples-a-blank-texture; Ooe (`0100BA20291FC000`): unityfs-shader-bundles-in-hunex-hpac-archives; Orbitals (`040004F027560000`): a-frame-the-mac-dropped-stays-queued-in-the-frame-history, ampere-forms-with-a-handle-in-a-register-and-sureds-other-operations, unreal-engine-56-iostore-shader-libraries-for-the-switch-2; Portal Knights (`0100437004170000`): hardwareopusdecoderfinalize-called-by-name, a-shop-service-accessor-that-does-not-initialize-ends-the-game, a-two-part-vertex-shader-with-two-pages-of-constants-before-vertexb, ...; Resident Evil Village Gold Edition (`0400B78024F7E000`): re-engines-32-gib-virtual-allocator-and-69-gib-gpu-pool-on-switch-2, float-blend-clamp-nvncommandbuffersetfloatblendclamp, handles-built-under-a-guard-the-reads-guard-cannot-be-tied-to; STREET FIGHTER 6 (`040078001CCF6000`): exact-sparse-virtual-pool-backing-overlap-and-olog-m-interval-table, nvn2-argument-block-reuse-and-slot-patching, unread-and-fullscreen-triangle-attachment-load-elision; SnowRunner (`0400B3E026C64000`): a-present-interval-that-is-the-games-only-limit-in-display-mode, sabers-shader-caches-in-padded-zip-archives; Space Marshals 3 (`0100FC10159EC000`): switch-vulkan-vk_layer_nn_vi_swapchain-a2b10g10r10_snorm_pack32-and-etc2eac--full-astc-formats, pixelbite-crab-bar-spir-v-archives-helper-opname-stripping-and-duplicate-stage-inputs; Star Wars Outlaws (`0400FED0215A4000`): overwritten-dynamic-resolution-render-targets-outrunning-tu_pass-and-mem_trim, nvn2-acceleration-structure-transforms-vertex-formats-flags-postbuild-reports-and-shrunk-guestsize-tracking, nvn2-fast-clear-index-registration-dlss-getmaxevaluationentries-and-dirtytilemap-commands, ...; Super Woden Rally Edge (`010066C027434000`): nvntexturebuildergetviewoffset-nvntextureviewcompare-nvnblendstatesetadvancednormalizeddst, eventfd-needs-no-network; The Outer Worlds (`0100626011656000`): an-unreal-add-ons-own-shader-code-archives, unreal-pak-compression-names-are-compared-without-case; Until Then (`010019C023004000`): render-passes-of-more-than-one-subpass, godots-shader-cache-holds-the-spir-v-of-every-variant, one-library-for-thousands-of-vulkan-shaders-exhausts-memory-at-the-link; Windswept (`0100B3202490A000`): a-game-that-draws-its-whole-frame-with-opengl-on-android; Wo Long Fallen Dynasty Complete Edition (`04009360204A8000`): large-shader-splits-exhausting-memory-in-shader_splitpy; Yakuza 0 Director's Cut (`0400BBB020FF0000`): queue-builder-size-getters, sllz-compressed-shaders-in-parc-archives-and-the-executable.
- Code of their own (`patches.py`) or a list of cuts to write by hand (34): Atelier Escha & Logy: Alchemists of the Dusk Sky DX (`0100E5600EE8E000`), Atelier Resleriana: The Red Alchemist & the White Guardian (`01000F9020CD4000`), Crysis 2 Remastered (`0100582010AE0000`), Crysis 3 Remastered (`0100CD3010AE2000`), Crysis Remastered (`0100E66010ADE000`), DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH (`010078D000F88000`), Disgaea 5: Alliance of Vengeance (`0100E5F0000C0000`), Donkey Kong Bananza (`01001CD475D56000`), FINAL FANTASY VII (`0100A5B00BDC6000`), GRANDIA (HD Collection) (`0100E0600BBC8001`), GRIME II (`010003402954C000`), Gal Guardians: Demon Purge (`0100B5301A180000`), Galleria CN (`01007010157B4000`), Hello Kitty Party Land (`01001340271EC000`), JoJo's Bizarre Adventure: All-Star Battle R (`010017A0128C4000`), METAL GEAR SOLID 2: Sons of Liberty - Master Collection Version (`0100A4301AA0C001`), METAL GEAR SOLID 3: Snake Eater - Master Collection Version (`010047F01AA10001`), MY HERO ONE'S JUSTICE 2 (`01007E700DBF6000`), Mario + Rabbids® Sparks of Hope (`0100FC60185AE000`), MotoGP™18 (`0100361007268000`), NARUTO SHIPPUDEN™: Ultimate Ninja® STORM 3 Full Burst (`01006BB00800A000`), Nintendo Switch Sports (`0100D2F00D5C0000`), ONE PIECE: Grand Gourmet (`01008BF025F34000`), ONE PIECE: Pirate Warriors 4 (`010089C00DA6A000`), Romancing SaGa 3 (`0100D0400D27A000`), Samurai Warriors 5 (`0100B28014132000`), Super Mario Bros. 35 (`0100277011F1A000`), Tape to Tape (`0100D830204E0000`), Teenage Mutant Ninja Turtles: Shredder's Revenge (`0100FE701475A000`), The Elder Scrolls V: Skyrim (`01000A10041EA000`), Uncharted Waters IV with Power-Up Kit HD Version (`0100F0E0136BE000`), Valkyria Chronicles 4 (`01005C600AC68000`), Wargroove (`01000F0002BB6000`), Xenoblade Chronicles 2: Torna - The Golden Country (`0100C9F009F7A000`).
- OpenGL games (`gl_capture.tsv`) (27): see "OpenGL games" below.
- Their launcher file sets switches no code here reads, or calls the game unfinished (`android.tsv`) (23): A-Train: All Aboard! Tourism (`0100A3E010E56000`), Another Eden Begins (`0100F3E024DFC000`), DEMONS' NIGHT FEVER (`0100B8E026374000`), Doodle Games Bundle (`010002B013452000`), Dōkyūsei: Bangin' Summer - Home Edition (`01008DB0202DA000`), Five Nights at Freddy's: Sister Location (`01003B200E440000`), Flight Simulator 2026 (`01001BE027AC2000`), Freddy Fazbear's Pizzeria Simulator (`01009C000E442000`), GRANDIA II (HD Collection) (`0100E0600BBC8002`), METAL GEAR SOLID - Master Collection Version (`0100C1301A9C2000`), Muv-Luv REMASTERED (`0100F3F01D6EE000`), Perky Little Things (`01005CD012DC0000`), PowerWash Simulator (`0100926016012000`), SUPER ROBOT WARS T (`01006C900CC60000`), SUPER ROBOT WARS V (`0100CA400E300000`), SWORD ART ONLINE: FATAL BULLET Complete Edition (`01005DF00DC26000`), Saints Row: The Third - The Full Package (`0100DE600BEEE000`), The Great Ace Attorney Chronicles (`0100D7F00FAAA000`), Ultimate Custom Night (`010033500E444000`), Valkyria Chronicles (`0100CAF00B744000`), Yu-Gi-Oh! Legacy of the Duelist : Link Evolution (`010022400BE5A000`), 魔界戦記ディスガイア７ (`01008D501A326000`), 마계전기 디스가이아 4 리턴 (`0100D8400F816000`).
- A `game.tsv` key no code here reads (multi-program titles: `program_of`) (22): Assassin’s Creed Brotherhood (`0100670014482001`), Assassin’s Creed Revelations (`0100670014482002`), Assassin’s Creed Revelations — The Lost Archive (`0100670014482003`), BLUE REFLECTION Quartet (`0100DBD024EF6001`), BLUE REFLECTION Quartet (`0100DBD024EF6002`), BLUE REFLECTION Quartet (`0100DBD024EF6003`), BLUE REFLECTION Quartet (`0100DBD024EF6004`), BLUE REFLECTION Quartet (`0100DBD024EF6005`), Baten Kaitos I (`0100C07018CA6001`), Baten Kaitos II (`0100C07018CA6002`), CHRONO CROSS (`0100AC20128AC001`), Child of Light Ultimate Edition (`01006C70146A2001`), Deathsmiles I・II (`01009120119B4001`), Deathsmiles I・II (`01009120119B4002`), KINGDOM HEARTS Theater (`010090C022978005`), METAL GEAR SOLID 4: Guns of the Patriots - Master Collection Version (Database) (`0100D0B01C4F4001`), METAL GEAR SOLID 4: Guns of the Patriots - Master Collection Version (MGS1) (`0100D0B01C4F4003`), RADICAL DREAMERS (`0100AC20128AC002`), Super Mario 3D All-Stars: Super Mario Galaxy (`010049900F546003`), Valiant Hearts: The Great War (`01006C70146A2002`), XCOM 2 Collection: War of the Chosen (`0100D0B00FB74002`), XCOM 2 Collection: XCOM 2 (`0100D0B00FB74001`).
- A `game.tsv` key no code here reads (18): ARK: Survival Evolved - Ultimate Survivor Edition (`0100D4A00B284000`), BLUE REFLECTION Quartet (`0100DBD024EF6000`), Bulletstorm: Duke of Switch Edition (`01003DD00D658000`), DELTARUNE (`0100A0D022A68000`), Drag x Drive (`040041601D83A000`), EA SPORTS FC 26 (`0400C460219B2000`), Gas Guzzlers Extreme (`0100366013DA8000`), Hatsune Miku: Project DIVA MEGA39's (`0100F3100DA46000`), Kao the Kangaroo (`0100956016464000`), Kingdom Come: Deliverance - Royal Edition (`0100650018FE0000`), Milk inside a bag of milk and Milk outside a bag of milk (`0100DBA0193F6000`), Samurai Jack: Battle Through Time (`01006C600E46E000`), Shrek 2 Remastered (`01000750246F0000`), Spelunky 2 (`01007EC013ABC000`), SpongeBob SquarePants: Battle for Bikini Bottom - Rehydrated (`010062800D39C000`), The Pyraplex (`0100BBD00D9D6000`), TowerFall (`0100A1C00359C000`), WRC 9 FIA World Rally Championship (`01001A0011798000`).
- Files the importer does not know (a reader's own table, a capture or a prewarm seed) (15): Beyond Good & Evil - 20th Anniversary Edition (`0100E0A01DD20000`), Disney Epic Mickey: Rebrushed (`0100DA201EBF8000`), Fire Emblem Warriors (`0100EAE003A5A000`), GRID Autosport (`0100DC800A602000`), Hitman: Absolution (`010037C022390000`), MELTY BLOOD: TYPE LUMINA (`01001E30126A0000`), Mortal Kombat: Legacy Kollection (`01005E902232A000`), NARUTO SHIPPUDEN: Ultimate Ninja STORM 4 ROAD TO BORUTO (`010084D00CF5E000`), Shadowverse: Champion's Battle (`01003B90136DA000`), Star Overdrive (`010047E01EA24000`), Super Mario Galaxy 2 – Nintendo Switch 2 Edition (`0400FD8022DAA000`), THE KING OF FIGHTERS XIII GLOBAL MATCH (`0100DC701A388000`), Taxi Chaos 2 (`0100FDE0228C6000`), WRC Generations - The FIA WRC Official Game (`0100041018810000`), Ys Memoire: The Oath in Felghana (`0100F4001E3A0000`).
- Shaders the game compiles at start-up, with no captured rows (the same as the other ACA NEOGEO titles above) (16): ACA NEOGEO METAL SLUG (`0100EBE002B3E000`), ACA NEOGEO METAL SLUG 3 (`0100BA8001DC6000`), ACA NEOGEO METAL SLUG 4 (`01009CE00AFAE000`), ACA NEOGEO METAL SLUG 5 (`01004C000AFDC000`), ACA NEOGEO THE KING OF FIGHTERS '94 (`0100EB2001DCC000`), ACA NEOGEO THE KING OF FIGHTERS '95 (`01009DC001DB6000`), ACA NEOGEO THE KING OF FIGHTERS '96 (`01006F0004FB4000`), ACA NEOGEO THE KING OF FIGHTERS '97 (`0100170008728000`), ACA NEOGEO THE KING OF FIGHTERS '98 (`0100B42001DB4000`), ACA NEOGEO THE KING OF FIGHTERS 2001 (`010048200AFC2000`), ACA NEOGEO THE KING OF FIGHTERS 2002 (`0100CFD00AFDE000`), ACA NEOGEO THE KING OF FIGHTERS 2003 (`0100EF100AFE6000`), Arcade Archives TETRIS THE ABSOLUTE THE GRAND MASTER 2 PLUS (`0100EE601A408000`), Atari 50: The Anniversary Celebration (`010099801870E000`), Cave Story+ (`0100B7D0022EE000`), Tetris® Forever (`0100FAA020246000`).
- The fork or project copy has no profile folder the importer can read (10): Catherine: Full Body (Korean / Chinese release) (`0100BC4010896000`), Farming Simulator: Nintendo Switch Edition (`0100D04004176000`), Mario Kart 8 (`000500001010EC00`), Musou Orochi 2 Ultimate (`0100153006300000`), Street Fighter® 30th Anniversary Collection (`0100024008310000`), The Bridge Curse: Road to Salvation (`01006BD019A78000`), The Duskbloods Network Test (`0400D1D02399A000`), Umineko no Naku Koro ni Saku ~Nekobako to Musou no Koukyoukyoku~ (`01006A300BA2C000`), 三国志13 威力加强版 (`0100A9700F27A000`), 三国志8 REMAKE 威力加强版（实验） (`010019D01D736001`).
- They need a `DM_` switch no code here reads (7): Endless Ocean Luminous (`010067B017588000`): DM_VK_BEZEL_SSBO_FAST; Fire Emblem Warriors (`0100F15003E64000`): DM_VK_TBUF_GW_SB (DM_VK_SB_GW does it here); MOBILE SUIT GUNDAM SEED BATTLE DESTINY REMASTERED (`010093C01F256000`): DM_VK_TU_NOLRZFC; Snipperclips (`0100704000B3A000`): DM_PAD_TYPE; Sunseed Island (`01002960228C4000`): DM_MOVIE_IDLE_EOS; The Hong Kong Massacre (`01001950137D8000`): DM_HKM_RES1080, DM_HKM_SKIPALL, DM_HKM_SKIPINTRO; The Plucky Squire (`01006BD018B54000`): DM_VK_RP_BAR_NARROW.
- An OpenGL window on Android (6): see "OpenGL games" below.
- OpenGL games (`gl_capture.tsv`): no OpenGL window here (27): Barony (`0100A4E00F670000`), Chicory: A Colorful Tale (`0100DEC01622A000`), Darkest Dungeon (`01008A700989A000`), Darkest Dungeon (`01008F1008DA6000`), Downwell (`010093D00C726000`), Eigengrau (`010079701C15C000`), Hyper Light Drifter - Special Edition (`01003B200B372000`), Katana ZERO (`010029600D56A000`), LIMBO (`01009C8009026000`), Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy – Deluxe Edition (`0100FB700D224000`), Mecha Ritz: Steel Rondo (`0100584014660000`), NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (`01003F800CF5C000`), Risk of Rain Returns (`0100D1801A0F4000`), River City Girls Zero (`0100E2D015DEA000`), Shantae (`0100430013120000`), Sir Happenlance (`010082101943E000`), Sophstar (`01000EF0185BE000`), TetherGeist (`0100B05026436000`), The Case of the Golden Idol (`0100D1C01B5B6000`), The Cosmic Wheel Sisterhood (`010013401ABDC000`), The Journey Down Trilogy (`01008EF00C900000`), Tiny Thor (`010002401AE94000`), Tomb Raider I-III Remastered Starring Lara Croft (`010024601BB16000`), Tomb Raider IV-VI Remastered (`0100BC101C896000`), Unrailed! (`010042C011476000`), Xuan Yuan Sword: Mists Beyond the Mountains (`010037C01B982000`), Yoku's Island Express (`010002D00632E000`).
- Their launcher file sets switches no code here reads, or calls the game unfinished (`android.tsv`) (12): Another Eden Begins (`0100F3E024DFC000`), Doodle Games Bundle (`010002B013452000`), Dōkyūsei: Bangin' Summer - Home Edition (`01008DB0202DA000`), Five Nights at Freddy's: Sister Location (`01003B200E440000`), Freddy Fazbear's Pizzeria Simulator (`01009C000E442000`), Muv-Luv REMASTERED (`0100F3F01D6EE000`), Perky Little Things (`01005CD012DC0000`), SWORD ART ONLINE: FATAL BULLET Complete Edition (`01005DF00DC26000`), Saints Row: The Third - The Full Package (`0100DE600BEEE000`), Ultimate Custom Night (`010033500E444000`), Valkyria Chronicles (`0100CAF00B744000`), Yu-Gi-Oh! Legacy of the Duelist : Link Evolution (`010022400BE5A000`).
- A `game.tsv` key no code here reads (multi-program titles: `program_of`) (7): BLUE REFLECTION Quartet (`0100DBD024EF6001`), BLUE REFLECTION Quartet (`0100DBD024EF6003`), BLUE REFLECTION Quartet (`0100DBD024EF6004`), KINGDOM HEARTS Theater (`010090C022978005`), METAL GEAR SOLID 4: Guns of the Patriots - Master Collection Version (Database) (`0100D0B01C4F4001`), METAL GEAR SOLID 4: Guns of the Patriots - Master Collection Version (MGS1) (`0100D0B01C4F4003`), Super Mario 3D All-Stars: Super Mario Galaxy (`010049900F546003`).
- A `game.tsv` key no code here reads (8): BLUE REFLECTION Quartet (`0100DBD024EF6000`), DELTARUNE (`0100A0D022A68000`), Drag x Drive (`040041601D83A000`), Hatsune Miku: Project DIVA MEGA39's (`0100F3100DA46000`), Kingdom Come: Deliverance - Royal Edition (`0100650018FE0000`), Spelunky 2 (`01007EC013ABC000`), SpongeBob SquarePants: Battle for Bikini Bottom - Rehydrated (`010062800D39C000`), WRC 9 FIA World Rally Championship (`01001A0011798000`).
- Files the importer does not know (a reader's own table, a capture or a prewarm seed) (4): Beyond Good & Evil - 20th Anniversary Edition (`0100E0A01DD20000`), NARUTO SHIPPUDEN: Ultimate Ninja STORM 4 ROAD TO BORUTO (`010084D00CF5E000`), Super Mario Galaxy 2 – Nintendo Switch 2 Edition (`0400FD8022DAA000`), WRC Generations - The FIA WRC Official Game (`0100041018810000`).
- They need a `DM_` switch no code here reads (2): Snipperclips (`0100704000B3A000`): DM_PAD_TYPE; Sunseed Island (`01002960228C4000`): DM_MOVIE_IDLE_EOS.
- An OpenGL window on Android, which this app does not have (5): 30XX (`010059B017F9E000`), FM24 Touch (`01008B101B87A000`), Fire Emblem: Shadow Dragon and the Blade of Light (`0100A12011CC8000`), Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy DX+ (`0100FDB00AA80000`), The Smurfs Mission Vileaf (`010040A01407E000`).
- The `programs` key: one profile for two programs (as above) (1): METAL GEAR SOLID 4: Guns of the Patriots - Master Collection Version (`0100D0B01C4F4000`).
- A Switch 2 profile with an alias region of 12 GiB or more (3): MOUSE: P.I. For Hire (`040094B02455C000`), Starsand Island (`0400C3F0272EE000`), Yakuza Kiwami (`0400F65024266000`).
- Still as said above: changes of `ttdat.py`, `ue_cvar.py` or `hle_movie.c` (2): ABZU (`0100C1300BBC6000`), LEGO MARVEL Super Heroes 2 (`01007690040A0000`).
- Still as said above: a movie change for every game and a play history key (2): Gabby's Dollhouse: Ready to Party (`0100F69020BD8000`), Umamusume: Pretty Derby – Party Dash (`0100F9301B30C000`).
- A shader reader that is not here (1): Zombie Army 4: Dead War (`01000BF0152FA000`).
- Its author calls it work in progress, not playable (1): Nights of Azure 2: Bride of the New Moon (`0100628004BCE000`).
- Another release of a game that came in later, with no profile of its own left in its project: Pokémon FireRed Version (Spanish Ver.) (`0100EB702342C000`).
- A cut of nxnative's `engine_patches.py` (as above) (1): Atelier Lydie & Suelle: The Alchemists and the Mysterious Paintings (`0100512005AD2000`).
- Two app changes of its own that are not here (peanuts-native #2344 and its partner) (1): Scott Pilgrim EX (`0100D59022590000`).
- Its shader table names asset folders the publish check reads as private data (`Users/...`), and the table cannot be edited (1): Azur Lane: Crosswave (`010065D012FA0000`).
- Its author's runs never worked (1): Hellboy Web of Wyrd (`010066A019BAA000`).
- Its profile has shader facts and pairs and no `shader_map.tsv`, which Prepare needs (1): Resident Evil Revelations 2 (`010095300212A000`).
- Its `game.tsv` names no build (1): Infernax (`01007E401190C000`).

## OpenGL games (2026-12-28)

This app now shows games that draw their whole picture with OpenGL ES (`dm/gfx/vk_android/vka_glwin.inc`, [how](../reference/rendering.md#games-that-draw-with-opengl-on-android)). Nothing of it has run on a
phone yet. Taken, untested: Undertale, Katana ZERO, LIMBO, Chicory, Downwell, Hyper Light Drifter, Risk of Rain Returns, TetherGeist, The Cosmic Wheel Sisterhood, The Case of the Golden Idol, both releases of
Layton's Mystery Journey, FM24 Touch, The Journey Down Trilogy, NARUTO SHIPPUDEN: Ultimate Ninja STORM 4, Darkest Dungeon (`01008F1008DA6000`), The Smurfs: Mission Vileaf, Windswept, Sophstar and Mecha Ritz: Steel Rondo. Balatro, Well Dweller and Digimon Story Cyber Sleuth were in
the tree already and are now offered. Fate/stay night, Fate/hollow ataraxia, Mega Man Legacy
Collection, Webbed and Factorio were offered before and had no window; DOOM 3 and Slay the Spire too, and they draw with a computer's OpenGL, which is converted only in part.

Left out, by what each needs. "Computer's OpenGL": calls that OpenGL ES does not have, more than the conversions here cover.

| Game | Needs |
|---|---|
| Shantae (`0100430013120000`) | the EXT direct state texture calls |
| River City Girls Zero (`0100E2D015DEA000`) | a computer's OpenGL 4.5; its movie shaders are compiled by its own GLSLC, with no captured rows |
| Tomb Raider I-III Remastered, Tomb Raider IV-VI Remastered | a computer's OpenGL, and a window that converts to sRGB |
| Eigengrau (`010079701C15C000`) | a computer's OpenGL 4.6 through GLEW, shaders that branch on `__VERSION__` |
| Unrailed! | FNA3D on a computer's OpenGL |
| Yoku's Island Express | a computer's OpenGL 4.5, clip distances |
| Barony (`0100A4E00F670000`) | a computer's OpenGL 3.2; not looked at closely |
| UnMetal (offered since before) | OpenGL 1.x's fixed functions: it is expected to stop or draw nothing |
| Xuan Yuan Sword: Mists Beyond the Mountains | NVN movie shaders compiled by its own GLSLC, with no captured rows |
| 30XX (`010059B017F9E000`) | its SDK module is named `subsdk0`; not checked in the loader |
| Fire Emblem: Shadow Dragon (`0100A12011CC8000`) | it has no RomFS; preparing such a game was not checked |
| Five Nights at Freddy's: Core Collection titles, Sister Location (`01003B200E440000`) | a computer's OpenGL 4.5 and switches of its own launcher file (textures cleared when made, array lists in shaders) |
| Darkest Dungeon (`01008A700989A000`, 1.0.2) | another release of the one taken, on SDK 3.6 with a memory layout of its own |
| Sir Happenlance (`010082101943E000`) | a computer's OpenGL 3.3, shaders that pick one of 32 textures by a variable |
| Tiny Thor (`010002401AE94000`) | its opening movie is drawn by NVN with shaders of its own GLSLC, with no captured rows |
## 1.9.3 (2026-12-28)
What the tools and the app did not read in other projects' profiles, looked at one by one. Taken since, all untested here: 78 games (their lines above are gone). What changed:
- **Collections** (`program_of`, `programs`, `launch_param`): Mac packing hints. Here each program is a profile and a pack of its own. The importer leaves the keys out and says so; `imported.tsv`'s `name` tells programs of one name apart.
- **Keys, files and launcher switches of other apps**: `KEYS_LEFT`, `FILES_LEFT`, `ANDROID_LEFT` and `OPTIONS_LEFT` in `tools/profiles/import_profile.py` list each with the reason it can go. A name that is not there still stops the import.
- **Tables that are a sample** (`shader_scan full`, `shader_coverage partial`): left out, so Prepare takes the dump's own.
- **Shaders made at the game's start, with no captured rows**: no project has the rows in its history. `glslc_outputs` in `game.tsv` makes the app save them on the phone: Prepare starts the game once and finishes with them.
- **Readers**: XCOM 2's shared shader buffers, version 5 and 7 UbiArt archives (Child of Light, Valiant Hearts), Chrono Cross's copied shader.
- Disgaea 4 Complete+ and the four SDK 1 ACA NEOGEO games: the sound fixes they were left out for are already in this app.
Still out, with the reason found:
| Game | What it needs |
| METAL GEAR SOLID 4 collection, programs 0 and 1 | program 0 would change the card of players who have program 2; program 1 is a database |
| BLUE REFLECTION Quartet, programs 0, 1, 3 and 4 | program 0 draws nothing; 1, 3 and 4 draw with shaders of program 2's files, and a library here is made of one program's |
| KINGDOM HEARTS Theater | its Vulkan shaders, saved from an owner's own game |
| Super Mario Galaxy (3D All-Stars) | a 32-bit game on Vulkan; Super Mario Galaxy has its own profile |
| DELTARUNE, Yu-Gi-Oh! Legacy of the Duelist, Five Nights at Freddy's Sister Location, Ultimate Custom Night, Freddy Fazbear's Pizzeria Simulator, 同級生, Doodle Games | OpenGL |
| Drag x Drive | a Switch 2 draw control and the Joy-Con 2 mouse |
| Hatsune Miku: Project DIVA MEGA39's | three movie and sound changes of nxnative's host |
| Kingdom Come: Deliverance | a reader of CryEngine's Oodle archives |
| Spelunky 2 | a memory alignment row in the host and a reader of its encrypted archive |
| SpongeBob: Battle for Bikini Bottom - Rehydrated | its `game.tsv` names no build |
| WRC 9, WRC Generations | graphics fixes, and a reader of the second one's archives; the first one's author has not shown it in play |
| Beyond Good & Evil - 20th Anniversary Edition | a reader of Jade's archives |
| Super Mario Galaxy 2 (Switch 2), Muv-Luv, Perky Little Things | they draw with Vulkan and their profile was tried on a Mac or another graphics layer alone |
| NARUTO STORM 4 | switches of its author's rewriter |
| SAINTS ROW: THE THIRD | a copy of drawn pictures back to memory (black without it) and a reader of its archives |
| Another Eden | came in on 2026-12-28 for the version that prepares every game again (below) |
| Valkyria Chronicles | a 32-bit game its author calls unfinished |
| SWORD ART ONLINE: FATAL BULLET | texture memory mapped in parts (title and icons black without it) and texture buffers read as 1D textures |
| Sunseed Island | a stopgap in its author's host; the cause is not known |
| Snipperclips | a pair of single Joy-Con, which this app does not offer the game |
The games of the list above with code of their own, or whose notes name a fix or reader this app lacked, were read one by one. 28 came in, all untested here: DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH (`010078D000F88000`); Samurai Warriors 5 (`0100B28014132000`); Zombie Army 4: Dead War (`01000BF0152FA000`); JoJo's Bizarre Adventure: All-Star Battle R (`010017A0128C4000`); Nintendo Switch Sports (`0100D2F00D5C0000`); Crysis Remastered (`0100E66010ADE000`); Crysis 2 Remastered (`0100582010AE0000`); Crysis 3 Remastered (`0100CD3010AE2000`); NARUTO SHIPPUDEN™: Ultimate Ninja® STORM 3 Full Burst (`01006BB00800A000`); NARUTO SHIPPUDEN: Ultimate Ninja STORM TRILOGY (`0100EC800800C000`); Teenage Mutant Ninja Turtles: Shredder's Revenge (`0100FE701475A000`); Xenoblade Chronicles 2: Torna - The Golden Country (`0100C9F009F7A000`); The Elder Scrolls V: Skyrim (`01000A10041EA000`); Atelier Lydie & Suelle: The Alchemists and the Mysterious Paintings DX (`01001A5014220000`); COTTON Fantasy (`0100F67016E1E000`); LUNARiA -Virtualized Moonchild- (`010020901D47E000`); GRIME II (`010003402954C000`); Super Woden Rally Edge (`010066C027434000`); Art of Balance (`01008EC006BE2000`); Ben 10: Power Trip (`01009CD00E3AA000`); LEGO MARVEL Super Heroes 2 (`01007690040A0000`); Tape to Tape (`0100D830204E0000`); Mario + Rabbids® Sparks of Hope (`0100FC60185AE000`); Romancing SaGa 3 (`0100D0400D27A000`); Uncharted Waters IV with Power-Up Kit HD Version (`0100F0E0136BE000`); Valkyria Chronicles 4 (`01005C600AC68000`); ABZU (`0100C1300BBC6000`); MotoGP™18 (`0100361007268000`).
What was left out of each, or added, is in `tools/profiles/imported_changes.tsv`, and the game's page says it. The lines of the section above that name them no longer hold.
What came with them, each with no effect on a game that does not ask for it: readers for Bethesda's BSA (Skyrim), CryEngine's CPCK (Crysis), Rebellion's Asura files (Zombie Army 4), the EMZ files of
Xenoverse 2, Fenrir's gzip records (Valkyria Chronicles 4) and zlib shaders in `main` (COTTON Fantasy); and the options `DM_VK_MIP_PREFIX` (Naruto Storm), `DM_NET_LOCAL_UDP` (Crysis) and
`DM_INIT_ORDER_REVERSE` (LUNARiA). `ttdat.py` already read LEGO MARVEL Super Heroes 2, and ABZU's `ue_cvar.py` change was for its 60 fps alone.
Night in the Woods (`0100921006A04000`) and Dungeons 4 (`0100F7901971C000`) were out because the rewriter's files are part of every game's key. A form that stopped the rewrite before
cannot change a game already prepared, and an earlier copy in `dm/tools/rewriter_equiv` keeps every key current, so neither makes any game prepare again. Night in the Woods needed the
unwind records read without a search table; Dungeons 4's thunk form was already in (Core Keeper's). Both untested; Dungeons 4 stays at its own 30 fps (nxnative's 60 needs its `unity_fps.py`).

Plants vs. Zombies: Battle for Neighborville (`0100C56010FD8000`, three requests), untested: a rewriter form of the same kind, Frostbite's earlier superbundle layout, and its reads of the
coverage mask, which the profile key `shader_coverage_one` answers in this title's shader package so that the shader chain stays as it is. Left out: nxnative's change to how missing shader
keys are noted (its `recording-missing-shader-keys-stalled-replay`), a stall seen with a partial library.

Still out:
- (Came in for the version that prepares every game again, 2026-12-28, untested here: The Outer Worlds (`0100626011656000`), Atelier Escha & Logy DX (`0100E5600EE8E000`), MY HERO ONE'S JUSTICE 2 (`01007E700DBF6000`), Hello Kitty Party Land (`01001340271EC000`), Another Eden Begins (`0100F3E024DFC000`) and Atelier Resleriana (`01000F9020CD4000`). The rewriter already had the two patch areas and the hops the far branches of two of them need. Atelier Resleriana's cuts of the SDK build it shares with THE HOUSE OF THE DEAD 2: Remake were not taken: they save addresses an iPhone lacks, and here the game gets 16 GB of them.)
- Host work: Disgaea 5 (`0100E5F0000C0000`): SDK 1.7.1's movie player and allocator (nx2android). Portal Knights (`0100437004170000`): a reader, two-page vertex constants and the shop service. Space Marshals 3 (`0100FC10159EC000`): its own Vulkan drawing (see 2.1.4, second round). Ooe (`0100BA20291FC000`): shader bundles in HPAC archives.
- Switch 2 games whose notes name large graphics work: as above. Fallout 4 also needs the BSA reader on that side, whose shader split has no reader modules.
- Its shaders were captured on a Mac while it ran, so Prepare cannot find them: Gal Guardians: Demon Purge (`0100B5301A180000`).
- Not run on Android by its author's own word: ONE PIECE: Grand Gourmet (`01008BF025F34000`).
- Its patches are cheats and options: ONE PIECE: Pirate Warriors 4, the Asian release (`010089C00DA6A000`). The release we have is another ID.
- Its reader decrypts the game's files with a key taken from the game: Wargroove (`01000F0002BB6000`).
- Its patch skips a network check and opens locked courses: Super Mario Bros. 35 (`0100277011F1A000`), whose service has ended. Here since 2.1.4, untested, from another profile without that patch (below).
- A repackaged copy of the Switch 2 game, which we have: Donkey Kong Bananza (`01001CD475D56000`).
- OpenGL, or one program of a collection: FINAL FANTASY VII, Galleria CN, Windswept, Five Nights at Freddy's, Demon Throttle; METAL GEAR SOLID 2 and 3, GRANDIA. Other work of this version.

## 2.0.1 (2026-12-28)

Looked at: the default branches and every pull request, open or closed, of nxnative, peanuts-native, nx2android and peanuts-kits, and the public code search by title ID and by name.

Taken, untested: SpeedRunners, SpeedRunners 2, Look Outside and Ravenswatch (peanuts-kits pull requests); SUPER ROBOT WARS 30 (`010022201229A000`, a copy of the Korean edition's profile, update 1.2.3 only);
the updates Grindstone 1.1.36, BioShock Remastered 1.0.3 and DRAGON BALL XENOVERSE 2 1.27.00.

Still out:
- HOT WHEELS INFINITE RUSH (Switch 2, `0400DBB02626E000`, nxnative 76d0dcd3, Unreal 5.7.4): this engine cuts the constructor of Unreal's allocator, and since 5.7 that constructor also stores two addresses the game reads later. nxnative writes them after the cut (`publication` in `ue_malloc.py`, 4f4e737c, with 386e3e315 for constructors that end in `retab`); `s2/dm/tools/ue_malloc.py` is an older one without any of it, so the one-line fix alone does nothing. It needs that part in the rewriter, a new Switch 2 module and a check of the other Unreal games' prepared code.
- KAMEN RIDER CLIMAX SCRAMBLE (`0100BDC00A664000`) and Winning Post 10 2026 (`01000AE025452000`): only in zFitness/nx2a-config-packages, which has no licence. Here since 2.1.4, untested, with the author's permission (below).
- FAST RMX's rectangle textures (Peanuts Native #3805): about 400 lines in the Vulkan replay, a rewrite of every shader that samples one. Its shader reader and music are in.
- Aeterna Noctis's glow above 1x (Peanuts Native #3139): about 250 lines in the shared resolution scale; at 1x nothing changes.
- FIFA 22's seven shaders with bindings chosen at run time: they need the translator, which would move the shader library of every game.
- Absolum 1.23 (peanuts-kits #123): it loads another module list, and what that does to games already prepared was not worked out.
- Asked for by players, with no profile in any project found: Kirby Fighters 2, Death Road to Canada, Record of Lodoss War: Deedlit in Wonder Labyrinth, Doki Doki Literature Club Plus, Harvest Moon: One World, GIGABASH, HUNTER×HUNTER NEN×IMPACT, PAW Patrol: On a Roll, Yet Another Zombie Survivors, Zumba Burn It Up, Devil May Cry 2, Trails of Cold Steel IV and WARRIORS OROCHI 4. nxnative keeps only a list of recorded pipelines for most of them, without build IDs or memory settings. Watch Dogs has no Switch release.
- Switch 2 pipeline lists recorded by nxnative: their keys are Metal's and lack state that `vka_gkey` holds; the Switch 2 host here reads `vk_prewarm.bin` only.

## 2.0.4 (2026-12-29)

Looked at: nxnative d8470df7, peanuts-native (main a22ce495, dev 3086b518, open pull requests), peanuts-kits 28310660 and its open pull requests, BananaNative 6f592a0b, Asterwake 2.0.0, Cherry 1.2.1, nx2android edb8b50, Polar 34b4d854.

Taken, untested: 50 games (`tools/profiles/imported.tsv`, the rows of this version); 44 from nxnative, five from peanuts-kits and one from a peanuts-native pull request.

Taken later the same day, also untested, each with what its shader reader lacked:
- ACE COMBAT 7: SKIES UNKNOWN DELUXE EDITION (`0100E3401D660000` and its cartridge edition `010039301B7E0000`): whole GLSLC outputs in an Unreal pak. nxnative also lets two cloud shaders ask for a texture's depth (its `a-query-only-texture-slot-with-no-other-instruction-gets-a-2d-binding`); that is the shader chain, not touched here: each profile's `shader_facts_manual.tsv` names the texture as 3D instead (added later, not checked in the game).
- Darksiders III (`0100F8F014190000`): nothing. Its shader code archives are Oodle entries of a version 9 pak, which the reader of One Piece Odyssey's LZ5 ones already hands to the decoder; a test in its form was added.
- CrossCode (`01003D90058FC000`): the shaders its engine, Kha, keeps in `main` as Haxe text (`ssr_kha_main.py`).
- Pokkén Tournament DX (`0100B3F000BE2000`): its version 4 `.drp` archives (`ssr_bndrp.py`).
- Monster Boy and the Cursed Kingdom (`01006F7001D10000`): its `.glslcobj` files (`ssr_glslcobj.py`).

Then Ni no Kuni: Wrath of the White Witch (`0100E5600D446000`, asked for by seven players): the profile of peanuts-kits #205, with the archive reader of peanuts-native #3847, the pages of #3848 done through this app's own web page code, and the Thumb code its 32-bit engine needed (`dm/tools/a32t`). Untested.

Still out:
- Chained Beasts (`0100B04026946000`): its solo mode closes and configures sockets through POSIX calls the host does not serve.
- Yu-Gi-Oh! Legacy of the Duelist (`010022400BE5A000`): OpenGL, and its speed follows the frame rate; two switches of nxnative's OpenGL window (`DM_GL_STRAY_SEMI`, `DM_GL_SWAP_INTERVAL`) had no equivalent here. Here since 2.1.4, untested: the first is done for every OpenGL game since 1.9.3, the second is the option `DM_GL_HALF_RATE`.
- Cars 3 (`0100744001588000`): brought for 2.1.9, see below.
- Ace Angler (`01007C50132C8000`): a reader of Unity bundles inside CRI CPK archives, whose type trees come from other files. That reader serves many games here, so it needs one of their dumps to prove nothing else changes.
- LEGO Harry Potter Collection (`010052A00B5D2000`, two requests): a decoder of LZHAM, native code in the app, and a depth mode that outlives a second `nvnDeviceInitialize`. Here since 2.1.8 with the decoder, untested. So is EA SPORTS FC 24 (`0100BDB01A0E6000`), from ibuhs/FC24iOS, whose patches are MIT by its README.
- Kingdom Come: Deliverance (`0100650018FE0000`, one request): a reader of its Oodle ZIPs, a 39-bit memory layout and host changes.
- Wargroove (`01000F0002BB6000`) and Wargroove 2 (`0100AD401A2F0000`), one request each: their asset packs are encrypted with a key taken from the game's code. Not done here on purpose.
- Sniper Elite V2 Remastered and Crypt Custodian (one request each), and the most asked for of the rest (FIFA 19, Attack on Titan 2 (here since 2.1.9), NARUTO Storm 2 and 4, EARTH DEFENSE FORCE 4.1, Capcom Fighting Collection 2): no open project has a profile. The build IDs, the module list and the memory layout can only be read from the game: a player's own survey is needed first.
- Pokémon Friends (account and add-on calls), DOOM (2016), Clubhouse Games, Street Fighter 30th, Tomb Raider I-III and IV-VI: host or rewriter work, not started.
- Older versions of games we have in a newer one (Atelier Ryza 1.0.0, Bayonetta 1.0, Metroid Dread 1.0.0, NieR 1.0.2, High On Life 1.0.0, It Takes Two 1.0.2 in peanuts-kits; 16 more in nxnative): the free update is the version our tables were made from.
- Borderlands: Game of the Year Edition 1.0.2: peanuts-kits and nxnative give `main` build IDs that differ in one digit (`...7868078d...` and `...7860078d...`). Ours is nxnative's, whose author ran the game; no dump here to settle it.

## 2.1.1 (2026-12-31)

Looked at: every branch and every open or closed pull request of the forks of nxnative, peanuts-native, peanuts-kits, nx2android, nx2arm, Ounce2NX, Asterwake and Polar (4,540 repositories, 13,238 commits), and
of 664 more repositories found by name, topic or code, with their forks (2,782 repositories, 14,467 commits). 236 title IDs in the first group had no profile here and 167 were already explained above.

Taken, untested here: 71 games (`tools/profiles/imported.tsv`, the rows of 2026-12-30), and a newer version of five: The Witcher 3 CE 4.05, LIVE A LIVE 1.0.1, Horizon Chase Turbo 2.6.1, Axiom Verge 1.0.5
and Taiko Risshiden V DX v196608. Of 14 of the games nobody says they ran them, on any device; their profiles were made from the game's own files: CONERU -DIMENSION GIRL-, Yasha Legends of the Demon Blade, Kemono Teatime, CRYMACHINA, Natsuno-Kanata: Beyond Summer, Noctuary, Dragon Loop, Shady Part of Me, Death end re;Quest Code Z, GIRLS MADE PUDDING, Sixtar Gate: STARTRAIL, Zumba - Galactic Marble Blast, CRYSTAR, Puyo Puyo Tetris 2.

Still out, with what each needs:
- Kingdoms of Amalur: Re-Reckoning (`0100EF50132BE000`, NamelessSaint8/nxhost 2d0276bd, MIT; played for an hour at 60 fps on a Legion Y700): a reader of its shaders, an aPLib pack inside `main`, and a change of the window pictures' format. The best tested of this list.
- A Hat in Time (`010056E00853A000`, 081944): a reader of its Zstandard chunks and a vertex rule of the shader chain. Shadows of the Damned (`010037A01F96C000`, 081944): a reader of Unreal Engine 3's compressed packages.
- Yomawari 1+2 and 3 (`010043D00BA32000`, `01007730185E4000`, 081944): a reader of their shader files.
- Castle Crashers (`010001300D14A000`, BalkrishanSingh): a rule of the shader translator (`shader_quad_prim_id`). Razion EX (`010032B013CE4000`, BalkrishanSingh): a zlib reader. N++ (`01000D5005974000`, BalkrishanSingh): a computer's OpenGL 3.2.
- GROOVE COASTER FUTURE PERFORMERS (`01003F80212D8000`, zxhzxhz): three fixes that add code to the game (`CAVES`), a kind of patch this app does not have. Without them it closes at the first save.
- I am Setsuna (`0100849000BDA000`, CowKillers, MIT; 60 fps on a Galaxy S23): six host patches, and 160 shaders in Unity bundles inside a CRI CPK archive.
- Phantom Breaker: Battlegrounds Ultimate (`010031101A490000`, zxhzxhz, never run): two shaders in its engine's NRO that no reader here takes.
- The Long Dark (`01007A700A87C000`, RibhuNoodleBoodle, experimental): a pool and a memory switch of another host. Game Builder Garage (`0100FA5010788000`, abossard): geometry shaders and its own host code.
- Rocket League 1.0.0 (`01005EE0036EC000`, user99672223): no picture was ever drawn. Toy Story: Retro Roundup! (`0100F98025BC0000`, jsbonsai): a computer's OpenGL 4.5 and a libretro core.
- Pillars of Eternity (`0100D6200E130000`, Desm0nt, MIT; plays on two Xiaomi): it runs inside the stock Unity player, another way of porting. Baldo (`0100A75005E92000`, CowKillers): its textures break.
- Heaven Dust (`010059100D928000`, CowKillers): the repository has no licence. Here since 2.1.4, untested, with the author's permission (below).
- Kingdom Come: Deliverance Royal Edition, Monster Hunter Generations Ultimate, GYLT, FNAF: Secret of the Mimic and the demos of Resonance, Frostpunk and Belmont's Curse: host or code changes, or no notes at all.
- Newer versions not taken: Cyberpunk 2077 v393216 (two modules more, and patches by build), Xenoblade Chronicles 3 3.0.0 (rows by build), Absolum 1.2.1 (its movie module is `subsdk0`, which in 1.1.x is NVIDIA's driver: one `modules` row cannot say both),
  LOLLIPOP CHAINSAW 1.21.1, Diablo II: Resurrected 1.0.35, DRAGON QUEST BUILDERS 2 1.7.3d, Tape to Tape 1.0.2 and FIFA 18 1.0.7 (another layout or patches by build).

## Looked at on 2026-12-31 and left out (nxnative, `main` at 2b815c3 and two open pull requests)

Judged from each profile's own notes and a search of the tools and host here; none was tried on a phone.

- RAIDEN FIGHTERS REMIX COLLECTION (`0100C0B022B4E000`): its 5,948 shaders are compressed GLSL sources inside `main`, taken out by nxnative's `dxlib_shaders.py` and compiled
  by the game's GLSLC in a serve mode. Neither is here, and compiling while it starts cannot list that many.
- Asphalt 9: Legends (`01007B000C834000`, nxnative pull request #4749): offline play needs its `patches.py` (code that rows cannot say) when the save has no current `gamedb.bin`,
  and its author's OpenGL blending and ASTC changes are not here.

## Brought on 2026-12-31 without the shader chain changes

- Clubhouse Games (`040047700D540000`, Switch 2): the profile and `nn::chat::ClearScreenSharingDisallowList` are here; nxnative's two shader chain fixes are not.
  - A vertex shader that never finished compiling in Metal's front end: a Metal compiler problem, not brought.
  - 80 pixel shaders (spot, box, point and directional lights among them) hold NVN2's fragment shader interlock inline, waiting on a driver counter at `c[0][0x650]`. The fix there
    (`AmpereInterlock.cs`) orders them with Metal's raster order groups, and a search found nothing here that fills the counter the shader waits on, so Android may need its own form:
    wrong lights or a GPU hang (not checked, no game files). It needs the decoder to note `SR_ORDERING_TICKET`, the pass in `s2`'s translator (Vulkan has
    `VK_EXT_fragment_shader_interlock`, not on every GPU), a rebuilt translator and the full chain procedure with a byte comparison; every Switch 2 game would translate again.

## 2.1.4 (2027-01-01)

Looked at: the forks and open pull requests of nxnative, peanuts-native, peanuts-kits, nx2android, nx2arm, Polar and cherry-native, nxhost, and public repositories that
hold a `game.tsv`. Eight games came in, all untested here: Yu-Gi-Oh! Legacy of the Duelist: Link Evolution (nx2android, MIT), Vampyr, METAL GEAR SOLID 2, Eiyuden Chronicle, Ys Memoire: Revelations in Celceta, WWE 2K18, the Asian release of
ONE PIECE: Pirate Warriors 4 and SWORD ART ONLINE Fractured Daydream. Left out:

- METAL GEAR & METAL GEAR 2 (`010083801AA14001`) and METAL GEAR SOLID 3 (`010047F01AA10001`), nxhost (MIT): they play there on a Legion Y700. Each is a program its collection's menu
  starts with a launch parameter (the language among it), and no profile of those menus (`...000`) exists anywhere. They need the menu's profile, or a profile key for the parameter
  (nxhost sets it with `DM_LAUNCH_PARAMETER`) and the host's side of it.
- Valkyria Chronicles (`0100CAF00B744000`), nxhost (MIT): a 32-bit game it runs with another processor engine and host services of its own. Our route rewrites the code ahead, and nobody
  has surveyed this game's Thumb code for it: that needs the game's files.
- Drag x Drive (`040041601D83A000`, Switch 2), nxnative: no unknown key is left in its profile, but play needs a Joy-Con 2 used as a mouse.
- Resident Evil Revelations 2 (`010095300212A000`), peanuts-native #857: 750,531 shaders with no list of the used ones, and its archives need the reader of #855. The rewriter's part (#856) is here.
- NARUTO SHIPPUDEN: Ultimate Ninja STORM 4 ROAD TO BORUTO (`010084D00CF5E000`), a fork of peanuts-native (MIT): a short note that claims no run, and switches set by an `env.txt` no code here reads.
- Yu-Gi-Oh! Legacy of the Duelist (`010022400BE5A000`), nx2arm: as in 2.0.4, two OpenGL switches were missing here. Here since 2.1.4 (see above).
- Parts of newer profiles of games already here, left out: `shader_key_skip` of Alien: Isolation (it changes the shader keys, so every player would prepare again, and players say it works), and
  `d16_pass_end` and `centroid_input` of Trails in the Sky 1st and 2nd Chapter and Trails through Daybreak II (no code here reads them).
- Included with the author's permission, untested: KAMEN RIDER CLIMAX SCRAMBLE (`0100BDC00A664000`), Super Mario Bros. 35 (`0100277011F1A000`), Winning Post 10 2026 (`01000AE025452000`), from zFitness/nx2a-config-packages fd79cae9. The permission covers these profiles alone, nothing else of that repository.
- Included with the author's permission, untested: Heaven Dust (`010059100D928000`), from CowKillers/heaven-dust-nx2android a652055a. The permission covers these profiles alone, nothing else of that repository.

## 2.1.5 (2027-01-01)

Looked at: every fork of nxnative, peanuts-native, peanuts-kits, nx2android, Asterwake and this app with commits in the last 60 days, code search by profile file names and by the title IDs players ask for most, the release files of the
repositories found, GitLab, Codeberg, other public Git servers, gists and the public collections of patches. The profiles of `seedds/nxnative` (`e6854355`) left out before were read again against today's host. What came in is in
`tools/profiles/imported.tsv` (the rows of 2027-01-01), all untested here.

A game that draws with Vulkan calls the phone's own driver here (`guest_vulkan`), so what nxnative's notes say of its Vulkan layer on Metal (subpasses, dispatches, descriptor limits, how the library is linked) is no reason to leave one out. What matters is
whether the game asks for something a phone's driver does not have.

Five games and one version were missing a small answer of the host, which is here now as a profile key for those that ask: Stella of The End and Summer Pockets REFLECTION BLUE (`movie_frame_rate`), Shantae: Risky's Revenge
(`movie_video_inputs`), Transistor (`clock_poll`), Space Marshals 3 (`vk_vi_layer`) and Absolum 1.23 (`build_modules`; peanuts-kits #123). They came in from nxnative `272fec4f` and that request, untested here too.

Still out, with what each needs:

- KINGDOM HEARTS - HD 1.5+2.5 ReMIX - (`010090C022978000`, the menu) and its Theater: with a profile of the menu the four games lose their own cards (`Pack.nupMembers`), and two of them are known to play.
- DOOM + DOOM II (`01008CB01E52E000`): its shaders are compiled by its own GLSLC out of a `.kpf` archive, which no reader here names.
- No More Heroes 1 and 2 (`0100F0400F202000`, `010071400F204000`): VFS3 archives with 64-bit offsets, and 32-bit code.
- Bluey's Happy Snaps (`01005970258FE000`): a store Unreal's allocator makes in its constructor. Fitness Boxing 2 (`0100073011382000`): a Unity rule about renderers freed before their culling ends. Pinball FX (`0100DA70186D4000`): shader archives in its DLC.
- PAYDAY 2 (`0100274004052000`): a reader of its bundles, and 16 GiB of address space.
- Plants vs. Zombies: Replanted (peanuts-kits #658) and Life is Strange 2 (#663): nothing in them that the profiles here lack.
- STAR OCEAN THE SECOND STORY R (`0100C5601A2E2000`, two requests): what exists for it has no licence.
- Newer versions not taken: Absolum 1.2.1, whose build IDs nobody has published (1.23 came in, see below), and Kill la Kill - IF 1.20 (`0100A3F00C536000`, its repository has no licence).

### Other editions of games already here

57 editions (another region or package) whose main program is, by its full build ID, one a profile here already takes: `tools/profiles/editions.tsv`, written by `tools/profiles/editions.py`. None was tried. The IDs of `main` are also those
of [blawar/titledb](https://github.com/blawar/titledb) (MIT). Whether an edition's `sdk`, `subsdk` and files are the same is only known when somebody prepares it: with another module Prepare stops and names it, and no shader table is shipped for them.

Left out:

- Metro: Last Light (`0100F0400E850000`): its name does not fit the profile whose program it would share. Piczle Colors (`010002A00D168000`): a demo.
- No source gives the name of `010016C00F474000`, `01009EB00EBAA000` and `01002E800E9D4000` (programs of The Witcher 3), `01003B701D174000` and `0100FCC01CC40000` (THE KING OF FIGHTERS XIII) and `0100787024044000` (Trails beyond the Horizon).
- Every edition whose build IDs are of versions no profile here takes, one of them The Witcher 3 (`0100BFE00E9CA000`, one request).

## 2.1.9 (2027-01-01)

Looked at: the 161 forks and related repositories changed that day, for profiles this app lacks, and the most asked for of the requests still open.

Taken, untested here: Attack on Titan 2 (`010034500641A000`, peanuts-kits #681; its author needed the LINKDATA reader of peanuts-native #4403, and `ssr_ktlink.py` here already reads those archives), Eiyuden Chronicle: Rising (#685, whose 60 fps cap is the corrected one), Super Meat Boy (#697) and BUNNY GARDEN 2 (#683).

Left out:

- RIICHI MAHJONG (`0400BD002562A000`, Switch 2), nxnative 6448b16d (MIT): its notes count on a shared correction of that commit for Unity 6000.0 (FMOD's output stream started twice), which is not here. The correction changes
  how other Unity 6000.0 games are prepared, so it needs a decision of its own.
- Worldless (`01005B801A82E000`), a fork of peanuts-native (branch `worldless-pr`, GPL-3.0-or-later): nobody has run it.

Asked for and without a profile in any open project. The build IDs, the module list and the memory layout can only be read from the game with its last update:

- Jujutsu Kaisen Cursed Clash (`01002FC012548000`, 32 players, and `010085401A454000`), Unreal Engine 4. A closed iOS app lists the second as playable; its profile is not public.
- Cricket 19 (`010022D00D4F0000`, 32 players).
- LEGO Marvel Super Heroes 2, **the other edition** (`0100D3A00409E000`, 24 players, newest update v393216). The one here (`01007690040A0000`) is another program, by the build IDs of `main` in
  [blawar/titledb](https://github.com/blawar/titledb): `20cd49f2ba64744d89d3e44228401bb5` against `794534b11cf3be40a1bf048a62200a89` (1.0.7) and `e21eae8cb858104393cabdb54781452f` (v393216), so our rows do not fit it. What a profile of it needs is little, if its files are as the titledb data suggest (not checked with the files):
  both are SDK 4.4.0, and our profile has no patch and no row tied to an address in `main`. So the memory, file and frame rate rows should serve as they are; the three other modules may be the same builds as ours (LEGO DC Super-Villains has the same three).
  To do with the files: read the four build IDs; split its shaders (our tables are of 1.0.7, and 429 of the 14,148 come from `main`); see whether the DAT names and index version are the same; and a run on a phone.
- EARTH DEFENSE FORCE 4.1 (`0100C7B013D18000`, 11 players), sold in Japan only.

`0100DAF710194000` and `0100523ACE3CE000`, asked for as Persona 3 Reload, are not Nintendo title IDs: they are packages a PC tool made from the Switch 2 game for the original Switch. The app plays the Switch 2 game
(`040091C0232EE000`), and a request for one of them now says so (`GameRequest.java` `CONVERTED`).

## For 2.1.9, a third look (2027-01-01)

The forks and projects above were read again for what changed since the last round: 177 branches of 157 commits, and new repositories with a licence this app can take.

- Brought, untested: DYNASTY WARRIORS 8: Xtreme Legends Definitive Edition (`0100E9A00CB30000`) and WARRIORS OROCHI 4 Ultimate (`010016A00AEC0000`), from QuinaPort (quinaaa/quinaport-android, GPL-3.0-or-later), an Android app for these two games; and Ooblets (`0100BA101712A000`, peanuts-kits #700).
- From QuinaPort's graphics code only the compare fix they need is here (`DM_VK_DENORM_CMP`). Left there: its resolution, camera, filter, shadow and cheat code, and its changes to clears on Mali, which its author says mend dark ground in WARRIORS OROCHI 4 on a Mali-G615.
- Brought, untested: Cars 3: Driven to Win 1.0.2 (`v131072`, both editions), with the reader of its `shaders.zip`, which 1.0.0 lacked too. Its fence commands already have host memory here. nxnative's split of large uniform updates is not brought.
- Newer versions seen and not taken: Pokémon Pokopia 3.0.0 (`v720896`, `main` 24b7f279…); LOLLIPOP CHAINSAW RePOP 1.22 (`v1310720`, `main` 89f76888…), a provisional profile with another layout; METAL GEAR SOLID: PEACE WALKER, Japan (`0100C6F01C4F8001`) 1.3.1 (`v196608`, `main` 623d6c46…), whose files are set up another way.
