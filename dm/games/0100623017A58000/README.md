# Alan Wake Remastered (`0100623017A58000`)

Base game 1.0.1 (the NACP display version; NCM version 65536), SDK 13.3.0, NVN, Remedy's engine (RFX shader archives and `.rmdp` data packages) with Havok and FMOD. The dump is one base package, no updates and no add-ons: three code modules (`main`, `rtld`, `sdk`) and a RomFS of 405 files, 15.52 GB — `.rmdp` packages with the game data and videos, 75 compiled `.shaderbin` files, Wwise-style sound banks and XML configuration. The profile and the shader tables were made from the user's own `.nup`, read in place. The first Android run (2026-11-30, Turnip v27 on a realme RMX3371) reached the frame loop at about 30 fps; some surfaces, notably the ground and terrain, were missing ([below](#found-on-this-game)). No Mac or iPhone run has been made.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 8 reports of 4 or 5 stars from 6 device models** (Adreno 660, Adreno 750, Adreno 650, Adreno 740, Adreno 810), app 1.8.4 to 2.0.8. The longest run is of 58 minutes. #2392, #2978, #3502, #5615, #5825, #5944, #5945, #6331.
- No report of a problem.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main sdk` | [`game.tsv`](game.tsv) | `main` imports only from `sdk`; there is no `subsdk` on this build |
| `romfs_marker shaders/build/switch` | `game.tsv` | the directory that holds the RFX shader archives, present in every copy of the game |
| `build v65536 1.0.1 main=6520258d00aea915839f16acdcf00682 sdk=2bf3519216f5b9d3e8ce26863c2e98b6` | `game.tsv` | the build IDs read from the two NSOs in the `.nup`'s ExeFS; fixed addresses must never run on another build |
| `mem_reserve`, `mem_alias`, `mem_stack`, `app_pool`, `sys_resource` | `game.tsv` | the survey's provisional partition: the NPDM declares no system resource, so `main` sets a heap of at most the pool − 64 MB and the 3.25 GB heap region holds it; refine after a real boot |
| `shader_groups /shaders/=shaders` | `game.tsv` | all shader archives are under `shaders/build/switch/` |
| `shader_note Alan Wake Remastered shaders` | `game.tsv` | the shader map's source description |

SDK 13.3.0 is older than Mario's SDK 16: NVN object sizes, API versions and service layouts differ, so any boot failure must be checked against [NVN objects](../../../peanuts-docs/reference/nvn-objects.md) rather than assumed to be the game's own code. The partition keys are guesses from the files, not measurements: [memory](../../../peanuts-docs/reference/memory.md) explains why they need a boot before they are trusted.

## Shaders

The 75 files under `shaders/build/switch/` are Remedy **RFX** archives (`RFX ` magic, a name, a list of included HLSL headers and their hashes, then the compiled programs). Each program is an NVN graphics code area ending at its 0x880-byte control section, with the code length at control `+0x704`. Vertex and pixel programs alternate: `StandardMaterial.shaderbin` alone holds 5,016 pairs, `Taken.shaderbin` 7,272. This needed a new general reader in `shader_split.py` ([shaders.md](../../../peanuts-docs/reference/shaders.md)), with `test_rfx.py` covering both stages, rejected lengths and the file dispatch without game data.

The full split reads **2,265 distinct shaders** (603 vertex, 1,658 pixel and 4 compute; the archives hold tens of thousands of programs, many byte-identical) and **3,797 variation pairs**, with no `[RED]` lines. It also writes four compute-shader answers (`local` / `shared`). No Vulkan shader library has been built from this package yet; whether the translator accepts every program is still open.

## Survey

Nothing was extracted from the `.nup`: `dm/tools/nup.py` listed its packages, `nup_meta.py --show` read the title, publisher and version, `profile_guess.py` read the ExeFS modules and RomFS through `.nup:base/...` paths, and `nacp.py` read the control data the same way. `shader_split.py` then split the shaders straight from those paths into `<game folder>/0100623017A58000-work/android-shaders/pkg.tmp/`. No game file was copied into the repository. The rewrite-site census and the imports-vs-hooks report have not been run, since `build_ipa_from_nsp.py --survey-only` takes a folder dump and no sparse stand-in was made for this game.

## Found on this game

- **Remedy RFX shader archives**: first game with this container; the reader in `shader_split.py` is general ([shaders.md](../../../peanuts-docs/reference/shaders.md)).
- **Missing ground / terrain, `NVN_FORMAT_BGR5A1` (`0x97`) with no Vulkan format**: the first phone run reached 30 fps (19.8 median, 8,340 frames) on a realme RMX3371 / Adreno 650 with Turnip v27, but the 2,432² terrain textures had no image or view. `vka_tex.c` now maps the BGR 16-bit family to their Vulkan equivalents ([rendering.md](../../../peanuts-docs/reference/rendering.md)); a retest is open.
- **Cutscenes held at ~19–20 fps with periodic stutter**: not the GPU (~2 ms), replay, file I/O, yield back-off or core handoff (`DM_YIELD_BACKOFF=0` and `DM_PREEMPT=1` made no difference). A `DM_HITCH_DUMP=120` run now samples the presenting thread at 120 ms into each stall alternating between the game's condvar (woken by `0x1012`, ~205 ms in the long stalls) and `AudioRenderSystem::Update`'s host queue-full wait; both the presenter and `0x1012` take that wait ([audio.md](../../../peanuts-docs/reference/audio.md)). `DM_HITCH_DUMP` had never worked on Android before the present clock was fixed ([threads.md](../../../peanuts-docs/reference/threads.md)); the SDK trampoline's argument block is also dumped under `DM_THR=1` ([threads.md](../../../peanuts-docs/reference/threads.md)). Skipping both waits with `DM_AUDREN_WAIT=0` reached 30.9 fps but caused 60,913 catch-up renders, silent and slow-motion cutscenes; `DM_AUDREN_CQ_WAIT=0` kept catch-ups at 54 but left the 20 fps lock and the presenter in the 15 ms wait. `DM_AUDREN_NOBLOCK=1` replaced both waits with a 5 ms rate limit on catch-up renders; a phone run (`0100623017A58000-20261130-202928.log`, Turnip v27) reached 29.9–30 fps with sound (3,000 of the last 3,000 frames not silent) and about 2,100 catch-up renders, and longframe condvar waits dropped to 2 frames / 0.2 s. In 3decker-NX it is Game settings › **Cutscene speed fix** (`option DM_AUDREN_NOBLOCK`, recommended on every phone; untested here). The profile's former `game_env DM_AUDREN_NOBLOCK=1` never reached the host (`game_env` answers the game's own `getenv`, `hle_os.c`). Polar had a profile key, `audren_noblock on`, that our `game.py` does not have ( [audio.md](../../../peanuts-docs/reference/audio.md)). The only remaining longframe is one 218 ms first texture use at 53 s. Resolved, apart from the initial texture upload.

## Status

Profile, shader tables and docs are in place; the RFX reader's unit tests and the Python doc tests pass. An APK of Polar (the fork this profile comes from; commit `81a3afa` is Polar's, not in this repository) ran on a phone with Turnip v27 (log `0100623017A58000-20261130-172837.log`): 8,340 frames, 19.8 / 30 / 32.7 fps (min / median / max), no crash, the log was stopped by the user. The missing terrain was traced to an unmapped BGR 16-bit texture format and a general fix is in `vka_tex.c`, pending a phone retest. 3decker-NX ships it. **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)) (see `CONTRIBUTING.md`, "Device evidence"); there is no `readiness.tsv` yet and no device run in 3decker-NX. Bring-up on the Mac, a run on the system driver, and a retest on Turnip after the format fix are still open, as in [03-bringup](../../../peanuts-docs/agents/03-bringup.md) and [06-dev-loop](../../../peanuts-docs/agents/06-dev-loop.md#checking-a-change-for-android).
