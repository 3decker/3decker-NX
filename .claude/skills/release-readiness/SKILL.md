---
name: release-readiness
description: Audit whether a 3decker-NX version is ready to release — version numbers, flavors (standard, legacy, mali), package names, changelog, CI-equivalent checks, the publish guard and prohibited files — without signing, publishing, pushing or installing anything. Invoked by the owner before naming a release.
disable-model-invocation: true
---

# Release readiness (audit only)

Inputs: the version the owner intends to release.

1. Version and packages: `android/app/build.gradle` (`nxVersion`, `nxVersionCode`, flavor logic, application IDs), the in-app changelog (`android/app/src/main/assets/3decker-nx/changelog-versions.md`), README's version notes. Signing is read from environment variables; never print or copy key files or passwords.
2. Checks (repository root; `PYTHONUTF8=1` on Windows), compared with the previous release's baseline:
   - `sh peanuts/scripts/check-publish.sh` → must print "clean".
   - `python peanuts/scripts/pr_ready.py`; `sh peanuts/scripts/check-profiles.sh`; `sh peanuts/scripts/check-runtime-profile.sh`; `sh peanuts/scripts/check-runtime-version.sh`.
   - Every `peanuts/tests/test_*.py`; the relevant `dm/tools/tests` suites; `python dm/tools/docs_patches.py --check`.
   - `CONTRIBUTING.md` "Checks of a release APK" for the APK itself.
   - `python -I tools/release/public_pages.py check --version <version>`: README.md, the download page and the team's compatibility table mention the version. Each MISSING line names the text to write (`docs/whats-new.tsv`, `tools/compat/team_tested.md`); read "How we differ" (README.md and the download page) and say if it is still true. `release.ps1` publishes the pages after the release; `tools/release/README.md` "The public pages".
3. Prohibited content: no game data, keys, packs, `.nup`, shader libraries, personal paths, LAN addresses, e-mails, or AI attribution in tracked files or messages since the last release (`git diff --stat <last tag>..HEAD`, grep).
4. Artifacts: confirm each intended APK exists for each flavor and carries the intended version (`aapt2 dump badging`), and note any flavor not built.
5. Device evidence: list what was actually run on a phone for this version, and what was not.

Do not sign, tag, publish, push or install. Report:
- Ready / not ready, with blocking items first.
- Commands and outcomes; pre-existing failures marked as such.
- Untested areas (flavors, Android versions, drivers, games).
