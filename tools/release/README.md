# Releasing 3decker-NX, and test builds beside it

## A test app beside the release

`-PnxTest=true` (with `-PnxApp=peanuts -PnxRelease=true`) builds the release as a second app, **3decker-NX Test** (`dev.threedecker.nx.test`), with
its own data, installed beside 3decker-NX (`dev.threedecker.nx`). Its build line on Home ends in `-test`, it is never offered an update, and its APK is
`3decker-nx-test[-legacy|-mali]-<version>.apk`. A test build so never has to replace the installed release, and going back to the published version never
needs an uninstall (which would delete the games, builds and settings).

```
cd android/app
./gradlew apk -PnxApp=peanuts -PnxRelease=true -PnxTest=true -PnxVersion=<version> [-PnxFlavor=legacy|mali] -PnxPackStage=<builder stage folder>
```

`-PnxTestName=<name>` (lower-case letters and digits) makes a second test app beside the first, `dev.threedecker.nx.test.<name>`: for a build with a higher version code, after which
Android would refuse the lower ones over the same app.

The test app starts empty: it needs its own keys, firmware and game folders (the release's data is not shared).

## Publishing a version

`release.ps1` does every step in order and stops at the first one that fails. Without `-Publish` it is a dry run: it checks and builds, nothing is tagged,
pushed or uploaded.

1. Put the release date in the in-app changelog heading (`## <version> (<date>)`), run `python peanuts/scripts/issue_forms.py` and `python peanuts/scripts/games_catalog.py --refresh`, commit.
   Give the new games their version: `python -I tools/compat/added.py next <version>`, then `python -I tools/compat/games_list.py build`, and commit both files.
   Write the notes with `docs/release-notes-template.md` and check them: `python -I tools/release/lint_notes.py --version <version>` (and the GitHub
   notes file: `python -I tools/release/lint_notes.py <notes file>`). A FAIL stops `release.ps1`; read the WARN lines too.
   Then the public pages' own texts, which nobody can write for you:
   - `docs/whats-new.tsv`: what the version brings, one row each in es, en and pt (a sentence or two).
   - `tools/compat/team_tested.md`: a row for each thing tested on a phone, with the version (or `<!-- <version>: no runs -->` when nothing was).
   - Only if it changed: "How we differ", in README.md and in the download page's `index.html` (branch `gh-pages`).
2. Dry run:
   ```
   .\tools\release\release.ps1 -Version <version> -PackStage <builder stage folder>
   ```
   If `changes/versions.tsv` still has `<version>` without a date (or `changes/next/` has fragments), it first does the history's release step itself:
   `history.py release <version> --date <the changelog's date>` and `history.py build`, then stops so you commit `changes/` and the APK's `history.tsv` and
   `history.json`; run it again after the commit. It does the same with README.md: it writes its figures and version list
   (`public_pages.py update`), and stops for the commit if they changed. Then it checks that README.md, the download page and the team table are ready for the version (`public_pages.py check`: it
   stops with a MISSING line for each text that is not there), a clean work tree, a free tag, the changelog heading, the issue forms, the changelog entry's notes (`lint_notes.py`); runs its list of tests (forms, Settings sections, notes, texts, history, compatible games, engines, saves, reports, updater); builds the
   standard, Legacy and Mali APKs (first checking that every engine's AARs (Dolphin, Cemu, Azahar, Game Boy, Nintendo DS, Nintendo 64) and the Switch 2 module are there, since the build leaves a
   missing engine out without an error); and checks each one's version, signature (apksigner must pass, one signer, the release certificate's full
   SHA-256, `-CertSha256`), changelog entry, every engine's native libraries (`check_apk_libs.py`, `expected_libs.tsv`; it warns of one that a phone with 16 KB memory pages could not load), that the engine libraries the notes tell of are the ones built with our patches (`check_engine_notes.py`, `engine_patches.tsv`: after building such an AAR, `check_engine_notes.py record <engine>`), dead bytes (`check-apk-holes.py`) and that no file in it, inside its zips too, holds
   the building account's name or a personal home folder (`check_apk_names.py`; `neutral_paths.py` takes such a path out of a library that is already built, same length).
3. Publish (the code and the release together, GPL):
   ```
   .\tools\release\release.ps1 -Version <version> -PackStage <builder stage folder> -Publish -Notes <notes file>
   ```
   It first checks the `-Notes` file with `lint_notes.py` as well, then tags `v<version>`, pushes the branch and tag to the private repo and to the public one, makes the release "3decker-NX <version>" with the standard
   APK first, then Legacy and Mali, and checks that GitHub calls it the latest with all three APKs. Last, it updates the public pages (below).

## Consoles to choose

`-Pieces` (dry run and publish alike) builds the standard app so that the player chooses which consoles to have, cuts it by `android/app/pieces.tsv` into a base and one `.split` per console
(`cut_pieces.py`), makes their small updates (`make_piece_patches.py`; from earlier versions when `android/app/out/pieces-<version>` is still there: keep those folders) and uploads all of it beside the
three whole APKs, which stay for everyone who wants one file. Use it for every version after the first one that had it: an app in pieces updates only from a release that has them.

## The size of the list of releases

Every installed app reads the newest 30 releases in one answer and refuses it over 4 MB. Each file of a release takes about 1.5 KB of it, so `release.ps1` adds up what the list
will weigh with the new release (`release_list.py`) and stops before anything is public when that passes 2 MB. `release_list.py --old` lists the small updates of the releases past the
newest three versions, which can be taken off; the APKs and the `.split` files stay. It deletes nothing by itself: `release.ps1 -Pieces` prints that list once the new release is out and checked, and then removes those files and nothing else; with `-KeepOldPatches` it only lists them.

## The list of added games

Every version's GitHub notes end with the full list of the games it adds, folded, in English and Spanish, and a second list of the games already there that
got a newer game version. `added_games.py` makes both from the profiles (the last public release against the commit that is released), so commit first:

```
python -I tools/release/added_games.py write <notes file> --version <version>   # adds it, or replaces the one that is there
python -I tools/release/added_games.py check <notes file> --version <version>   # what release.ps1 runs: it stops when the list is missing or old
```

## The public pages

`public_pages.py` keeps three pages up with each release. It writes only between their marks; every other word is written by hand.

| Page | Where | What the tool writes |
|---|---|---|
| Front page | `README.md` (`main`) | The number of games (from `games.tsv`), "What's new" and the list of versions |
| Download page | `index.html` (branch `gh-pages`) | The version's news in es, en and pt, and the number of games |
| Compatibility list | `COMPATIBILITY.md` (branch `compatibility`) | All of it: the team's runs and the reports. A GitHub bot also makes it again every day |

```
python -I tools/release/public_pages.py update  --version <version>            # README.md, here
python -I tools/release/public_pages.py check   --version <version>            # what is missing
python -I tools/release/public_pages.py pages   --version <version> --out <folder>   # both pages, to look at
python -I tools/release/public_pages.py publish --version <version>            # a dry run
python -I tools/release/public_pages.py publish --version <version> --push     # publishes both
```

`release.ps1 -Publish` runs the last one after the release is up and checked. If it fails (no connection, GitHub's limit), the release stays as it is and the
script says what to run again; a page already up to date is left alone. A beta does not touch the pages: `-Promote` does.
To change the download page by hand, edit a copy of `index.html`, keep its `<!-- news:begin -->` and `<!-- news:end -->` marks, and publish it with
`publish --only site --page <file> --push`.

**The full list of games** (`games/index.html`, branch `gh-pages`) is not made by `public_pages.py`: after publishing, make it again and commit it to `gh-pages`:

```
python -I tools/release/games_page.py android/app/src/main/assets/3decker-nx/games.tsv <version> <gh-pages worktree>/games/index.html
```

The signing key is read from `NX_SIGN_STORE`, `NX_SIGN_ALIAS`, `NX_SIGN_PASS`, or from the `KEY=value` lines of `-SignFile` (default
`.3decker-nx\sign.txt` in the user's folder). `-SkipBuild` checks APKs already in `android/app/out`; `-Force` lets a dry run go on past a dirty tree, a used
tag or an unreleased changelog, to try the script.

## The reports Worker's snapshot, at each version

`python -I tools/release/reports_snapshot.py refresh --repo <clone of 3decker-NX-reports>` makes `worker/snapshot.js` anew (the reports older than the newest
200, already reduced) and tests it; then commit and push it there, and deploy the Worker with it. `check` only says how many reports still fit. Between versions the
Worker's timer keeps the newer ones (`tools/reports/worker/grow.js`), so no daily deploy is needed. Both end with code 3 and `ALARM` when fewer than 300 fit in the live Worker, which
means the timer is not keeping up: deploy a new snapshot then, without waiting for a version. Code 4: the live Worker did not answer, so ask again later.
