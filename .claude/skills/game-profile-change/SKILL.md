---
name: game-profile-change
description: Workflow for adding or changing one game's profile in 3decker-NX (dm/games/<title ID>/ — game.tsv, patches, shader tables, README, game_env), including imports from other forks — verify title ID and build gates, keep it title-specific, update the lists and ledgers, and run the profile checks against the baseline.
---

# Game profile change

Inputs: title ID, the build/version concerned, and the change wanted (or the fork profile to import).

1. Read `CONTRIBUTING.md` "The profile rules" and "Adding a supported game", `dm/games/README.md` (keys), and the title's `dm/games/<id>/README.md` if present.
2. Verify the build: `game.tsv` `build` rows (main/module hashes), `package`, `shader_versions`. An address or offset is valid only for the build it was found in.
3. Decide scope: if the change would be true for every title, it is an engine change — stop and hand it to `native-runtime-specialist`; the engine change lands first, off by default, in a separate change set.
4. Imported profiles (other forks): review any `patches.py` statically, never execute downloaded code; keep the source's license and credit (NOTICE, README credits); a profile needs a shader map or an explicit Vulkan-only `shader_note`; a key our `game.py` does not support means the engine lacks that feature — leave the profile out rather than dropping the key silently.
5. The profile change set holds the profile, its kit notes (`peanuts/kits/games/<id>.tsv`) and its row in `dm/games/README.md`. Shipping the title is a **separate change**: `peanuts/release-titles.txt`, `android/app/gradle.properties` `nxGames` (the two lists must stay equal, `test_android_games`), the README game table/counts and the in-app changelog. `pr_ready.py` flags those files in a profile change. In 3decker-NX a title may ship untested so players can test and report it (`CONTRIBUTING.md`, "Device evidence", 3DECKER-NX note): mark it "not tested yet in this app" in the README table and the changelog, and say in its profile README where its evidence comes from.
6. New `game_env` switches or build-keyed host rows: classify them in `dm/tools/docs_patches.py`, then `python dm/tools/docs_patches.py` and `python dm/tools/docs_patches.py --check`.
7. Checks (repository root; `PYTHONUTF8=1` on Windows):
   - `python dm/games/game.py header <id> <tmp>/game.h`
   - `sh peanuts/scripts/check-profiles.sh`; `python peanuts/scripts/pr_ready.py`
   - from `dm/tools/tests`: `python -m unittest test_game_profile test_android_games test_patches test_docs`
   - from `peanuts/tests`: `python -m unittest test_game_ids test_kits`
   Compare failing counts with the base commit; only new failures count against the change.

Output: title/build summary, files changed, check results vs. baseline, and "untested on device" unless a run was observed (device, driver, build ID, what was seen).
