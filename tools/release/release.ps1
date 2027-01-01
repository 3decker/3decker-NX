<#
.SYNOPSIS
  3decker-NX: builds the three APKs of a version, checks them, and (with -Publish) tags it and makes its GitHub release. One command, in order, and it stops at the
  first thing that is wrong.

.DESCRIPTION
  Without -Publish it only checks and builds (a dry run): nothing is tagged, pushed or uploaded.
    1. Each game's history: while changes/versions.tsv has X.Y.Z without a date, it runs tools/history/history.py release X.Y.Z (with the
       changelog's date) and build, then stops for you to commit them. Then: the work tree is clean, the tag vX.Y.Z does not exist here or on GitHub, the in-app changelog has "## X.Y.Z (<date>)" (not "sin publicar"),
       the issue forms list X.Y.Z as the newest (peanuts/scripts/issue_forms.py --check), and the changelog's X.Y.Z entry passes
       tools/release/lint_notes.py (with -Publish, the -Notes file too: docs/release-notes-template.md). README.md's marked parts are written for X.Y.Z, and
       it stops while the version's texts (docs/whats-new.tsv), a team row (tools/compat/team_tested.md) or the download page's marks are missing
       (tools/release/public_pages.py check).
    2. The tests (those in the list below): issue forms, Settings sections, notes, texts, history, compatible games, engines, saves, reports, the updater.
    3. The standard, Legacy and Mali APKs (gradlew apk -PnxRelease=true), each checked: its versionName is X.Y.Z, apksigner verifies it and it has one
       signer, the release key (its certificate's full SHA-256 is -CertSha256), it carries the changelog's X.Y.Z entry, every engine's native libraries
       (tools/release/check_apk_libs.py, tools/release/expected_libs.tsv) no dead bytes (peanuts/scripts/check-apk-holes.py)
       and nothing that tells who built it (tools/release/check_apk_names.py). Before building,
       each engine's AAR (Dolphin, Cemu, Azahar, the Game Boy's three, Nintendo DS, Nintendo 64) and the Switch 2 module must be there: the build leaves a missing one out without an error.
  With -Publish, after all of that:
    4. Tag vX.Y.Z, push the branch and the tag to the private repo (private: main and 3decker-nx) and to the public one (origin: the same), so the code and
       the release go out together (GPL).
    5. The GitHub release "3decker-NX X.Y.Z" on 3decker/3decker-NX with -Notes, the standard APK uploaded first, then Legacy, then Mali; then it checks that
       GitHub calls it the latest release and that it has the three APKs.
    6. The public pages (tools/release/public_pages.py publish --push): the download page (branch gh-pages) and the compatibility list (branch
       compatibility). Last, and never a stop: the release is out already, so a failure only says which command to run again. Not for a beta: -Promote does it.

  -Beta (with -Publish): the same, but the GitHub release is a pre-release: only players with Settings › App › Beta updates on are offered it
  (UpdateCheck.pick), and GitHub's latest release stays the last stable one. -Promote: no build; the beta vX.Y.Z becomes a normal release, the latest,
  so every player is offered it (its notes may be replaced with -Notes).

  The signing key is read as in the build (NX_SIGN_STORE, NX_SIGN_ALIAS, NX_SIGN_PASS), from -SignFile's KEY=value lines when given; its contents are never printed.

.EXAMPLE
  .\tools\release\release.ps1 -Version 1.3.8 -PackStage <stage folder>                       # dry run: checks and builds
  .\tools\release\release.ps1 -Version 1.3.8 -PackStage <stage folder> -Publish -Notes notes.md
  .\tools\release\release.ps1 -Version 1.3.8 -PackStage <stage folder> -Publish -Beta -Notes notes.md   # a beta for Beta updates players
  .\tools\release\release.ps1 -Version 1.3.8 -Promote                                                     # the beta becomes the release for everyone
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version,
  [string]$PackStage = $env:NX_PACK_STAGE,
  [string]$SignFile = (Join-Path $env:USERPROFILE '.3decker-nx\sign.txt'),
  [string]$CertSha256 = '03d6a827c389dff2512174df04f1f98d899f4c55704bf3aadfb0cfe8fc83a8af',   # the release key's certificate (public; apksigner verify --print-certs)
  [string]$Notes,
  [string]$Repo = '3decker/3decker-NX',
  [string[]]$Flavors = @('standard', 'legacy', 'mali'),
  [switch]$Publish,
  [switch]$Beta,      # 3DECKER-NX: with -Publish, a GitHub pre-release (Beta updates players only)
  [switch]$Promote,   # 3DECKER-NX: an earlier -Beta release of -Version becomes the latest release, for everyone (nothing built or tagged)
  [string]$PatchCache = $(if ($env:NX_PATCH_CACHE) { $env:NX_PATCH_CACHE } else { Join-Path $PSScriptRoot '..\..\android\app\out\published' }),   # 3DECKER-NX: a folder for the earlier versions' APKs (about 1.3 GB a version, downloaded from GitHub): the small updates from them are made and uploaded (make_patches.py)
  [ValidateRange(1, 20)][int]$PatchVersions = 3,   # how many earlier versions get a small update, of those whose app takes them (2.1.7 on); an APK that is missing only leaves out its own
  [string]$Bsdiff = $env:NX_BSDIFF,            # the folder bsdiff4 was installed in (pip install --target <folder> bsdiff4); without it the small updates are about twice as big
  [switch]$Pieces,      # 3DECKER-NX: the standard app lets the player choose consoles (-PnxPieces=true), and the release carries each as an APK of its own beside the whole ones (cut_pieces.py, make_piece_patches.py)
  [switch]$KeepOldPatches,   # 3DECKER-NX: with -Pieces, only lists the small updates of older releases; without it they are removed from GitHub once the new release is out (the owner's standing yes, 2027-01-01)
  [switch]$SkipBuild,   # check APKs already in android/app/out instead of building them
  [switch]$Force        # a dry run on a work tree with changes, a used tag or an unreleased changelog (for trying this script); never with -Publish
)
$ErrorActionPreference = 'Stop'
if ($Beta -and -not $Publish) { throw '-Beta goes with -Publish' }
# 3DECKER-NX: the download page and the compatibility list of a release that is already out: whatever fails here is said, never thrown
function Publish-Pages {
  $again = "python -I tools/release/public_pages.py publish --version $Version --push"
  $keep = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  $code = 1
  try {
    Push-Location (Join-Path $PSScriptRoot '..\..')
    try {
      cmd /c "python -I tools/release/public_pages.py publish --version $Version --push 2>&1" | ForEach-Object { Write-Host "$_" }
      $code = $LASTEXITCODE
    } finally { Pop-Location }
  } catch { Write-Host "  $_" -ForegroundColor Yellow }
  $ErrorActionPreference = $keep
  if ($code -eq 0) { Write-Host '  ok  download page and compatibility list' -ForegroundColor Green }
  else { Write-Host "  $Version IS published; the download page or the compatibility list is not up to date (above). Run again: $again" -ForegroundColor Yellow }
}
if ($Promote) {
  if ($Publish -or $Beta) { throw '-Promote stands alone: the beta is built and published already' }
  $t = "v$Version"
  $pre = gh release view $t --repo $Repo --json isPrerelease --jq '.isPrerelease'
  if ($LASTEXITCODE -ne 0) { throw "no GitHub release $t on $Repo" }
  if ($pre -ne 'true') { throw "$t is not a beta (pre-release): nothing to promote" }
  $editArgs = @('release', 'edit', $t, '--repo', $Repo, '--prerelease=false', '--latest')
  if ($Notes) { if (-not (Test-Path $Notes)) { throw "no notes file $Notes" }
    & python -I (Join-Path $PSScriptRoot 'added_games.py') check $Notes --version $Version --ref $t; if ($LASTEXITCODE -ne 0) { throw "the notes need the list of the games $t adds (above)" }
    $editArgs += @('--notes-file', $Notes) }
  & gh @editArgs
  if ($LASTEXITCODE -ne 0) { throw "gh release edit $t failed" }
  $latest = gh api "repos/$Repo/releases/latest" --jq '.tag_name'
  if ($latest -ne $t) { throw "GitHub's latest release is $latest, not $t" }
  Write-Host "$t is now the release for everyone (the latest)." -ForegroundColor Green
  Publish-Pages
  exit 0
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$app = Join-Path $root 'android\app'
$out = Join-Path $app 'out'
$tag = "v$Version"
function Step($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Fail($t) { Write-Host "STOP: $t" -ForegroundColor Red; exit 1 }
function Ok($t) { Write-Host "  ok  $t" -ForegroundColor Green }
# a native command's stderr (git push prints its progress there) is text, not an error: with the output redirected, PowerShell 5 would stop on it
function Run($exe, [string[]]$a) {
  $keep = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & $exe @a 2>&1 | ForEach-Object { Write-Host "$_" }
  $code = $LASTEXITCODE; $ErrorActionPreference = $keep
  if ($code -ne 0) { Fail "$exe $($a -join ' ') returned $code" }
}

Set-Location $root

# ---- 1. Before anything
Step "Checks before building $Version"
if ($Force -and $Publish) { Fail '-Force is for dry runs only' }
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Fail 'python not found' }
# 3DECKER-NX: each game's history (changes/): while versions.tsv still has "$Version<TAB>-" (or next/ has fragments), the release step is done here,
# not by hand: history.py release moves changes/next/ to changes/$Version/ with the changelog's date, build writes the APK's history.tsv and .json.
# Then it stops for the commit, so the work tree check below and the APKs see the dated history. The next version is opened by the first fragment after it.
$vtsv = Join-Path $root 'changes\versions.tsv'
$undated = (Test-Path $vtsv) -and ((Get-Content $vtsv -Encoding UTF8) -match "^$([regex]::Escape($Version))\t-\s*$")
$pending = @(Get-ChildItem (Join-Path $root 'changes\next') -Filter *.tsv -ErrorAction SilentlyContinue).Count
if ($undated -or $pending) {
  $cl = Get-Content (Join-Path $app 'src\main\assets\3decker-nx\changelog-versions.md') -Raw -Encoding UTF8
  $d = [regex]::Match($cl, "(?m)^## $([regex]::Escape($Version)) \((\d{4}-\d{2}-\d{2})\)")
  if ($Force) {
    Write-Host "  (-Force) the history of $Version is not released yet ($pending fragments in changes/next): a real run releases it" -ForegroundColor Yellow
  } elseif (-not $d.Success) {
    Fail "the history of $Version is not released yet and the changelog has no '## $Version (YYYY-MM-DD)' heading: put the release date there first"
  } else {
    cmd /c "`"$py`" -I tools/history/history.py release $Version --date $($d.Groups[1].Value) 2>&1"
    if ($LASTEXITCODE -ne 0) { Fail "history.py release $Version failed (above)" }
    cmd /c "`"$py`" -I tools/history/history.py build 2>&1"
    if ($LASTEXITCODE -ne 0) { Fail 'history.py build failed (above)' }
    git status --short -- changes android/app/src/main/assets/3decker-nx/history.tsv android/app/src/main/assets/3decker-nx/history.json
    Write-Host "  history of $Version released, dated $($d.Groups[1].Value)" -ForegroundColor Green
    Fail "commit the history above (git add changes android/app/src/main/assets/3decker-nx/history.tsv android/app/src/main/assets/3decker-nx/history.json), then run this again"
  }
}
# 3DECKER-NX: the compatible games list (Settings › Help › Does my game work?, GameFinder): games.tsv from the shipped profiles and history (games_list.py),
# community.tsv a snapshot of the players' reports (community.py fetch, gh; once a day: skipped when the snapshot is already today's). Like the history,
# a change stops for the commit, so every release carries the list of its own profiles and the reports up to its day.
$ctsv = Join-Path $app 'src\main\assets\3decker-nx\community.tsv'
$today = Get-Date -Format 'yyyy-MM-dd'
if ($Force) {
  Write-Host '  (-Force) the compatible games list and the players'' reports are not refreshed in a dry run with -Force' -ForegroundColor Yellow
} else {
  if (-not ((Test-Path $ctsv) -and ((Get-Content $ctsv -TotalCount 1 -Encoding UTF8) -match "Snapshot $today"))) {
    cmd /c "`"$py`" -I tools/compat/community.py fetch 2>&1"
    if ($LASTEXITCODE -ne 0) { Fail 'community.py fetch failed (above): gh must be signed in' }
  }
  # what players say of the app (README.md and the download page): once a day too; an old count is no reason to stop a release
  $stars = Join-Path $root 'docs\stars.tsv'
  if (-not ((Test-Path $stars) -and ((Get-Content $stars -TotalCount 1 -Encoding UTF8) -match "up to $today"))) {
    cmd /c "`"$py`" -I tools/release/stars.py fetch 2>&1"
    if ($LASTEXITCODE -ne 0) { Write-Host '  the players'' opinions could not be read: the last count stays' -ForegroundColor Yellow }
    if (git status --porcelain -- docs/stars.tsv) { Fail 'commit docs/stars.tsv (the players'' opinions, above), then run this again' }
  }
  cmd /c "`"$py`" -I tools/compat/games_list.py build 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail 'games_list.py build failed (above)' }
  $lists = git status --porcelain -- android/app/src/main/assets/3decker-nx/games.tsv android/app/src/main/assets/3decker-nx/community.tsv
  if ($lists) {
    $lists
    Fail 'commit the compatible games list above (git add android/app/src/main/assets/3decker-nx/games.tsv android/app/src/main/assets/3decker-nx/community.tsv), then run this again'
  }
  Ok 'compatible games list and players'' reports up to date'
}
# 3DECKER-NX: the public pages (tools/release/public_pages.py): README.md's figures and versions are written here; the texts only a person can write (what the
# version brings, what was tested on a phone, the marks in the download page) are only checked to be there
if (-not $Force) {
  cmd /c "`"$py`" -I tools/release/public_pages.py update --version $Version 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail 'README.md could not be written for this version (above)' }
  if (git status --porcelain -- README.md) { Fail 'commit README.md (its figures and versions, written above), then run this again' }
}
cmd /c "`"$py`" -I tools/release/public_pages.py check --version $Version 2>&1"
if ($LASTEXITCODE -ne 0) {
  if ($Force) { Write-Host '  (-Force) a real run stops for the MISSING lines above' -ForegroundColor Yellow }
  else { Fail "the public pages are not ready for $Version (MISSING lines above)" }
} else { Ok "README, download page and team table mention $Version" }
function Check($bad, $why) { if ($bad) { if ($Force) { Write-Host "  (-Force) $why" -ForegroundColor Yellow; return $false } else { Fail $why } }; return $true }
if (Check (git status --porcelain) 'the work tree has changes: commit or set them aside first') { Ok 'work tree clean' }
$remoteTag = cmd /c "git ls-remote --tags origin refs/tags/$tag 2>nul"
if ($LASTEXITCODE -ne 0) { Fail "GitHub could not be asked whether $tag exists (git ls-remote failed): check the connection and try again" }   # 3DECKER-NX: an empty answer from a failed call read as a free tag
if ((Check (git tag -l $tag) "the tag $tag already exists here") -and (Check $remoteTag "the tag $tag already exists on GitHub")) { Ok "tag $tag is free" }
$changelog = Get-Content (Join-Path $app 'src\main\assets\3decker-nx\changelog-versions.md') -Raw -Encoding UTF8
$head = [regex]::Match($changelog, "(?m)^## $([regex]::Escape($Version)) \(([^)]*)\)")
if (-not $head.Success) { Fail "the changelog has no '## $Version (<date>)' heading" }
if (Check ($head.Groups[1].Value -match 'sin publicar|unreleased') "the changelog still says '$($head.Groups[1].Value)' for ${Version}: put the release date there") { Ok "changelog: $($head.Value)" }
cmd /c "`"$py`" -I peanuts/scripts/issue_forms.py --check 2>&1"
$formsOk = Check ($LASTEXITCODE -ne 0) 'the issue forms are not up to date: run python peanuts/scripts/issue_forms.py and commit them'
# 3DECKER-NX: the list of games in Settings > About > Games. Only the first project's catalog.yml writes it by itself, so here nobody noticed when it stayed behind
cmd /c "`"$py`" -I peanuts/scripts/games_catalog.py --check 2>&1"
if (Check ($LASTEXITCODE -ne 0) 'the game catalog is not up to date: run python peanuts/scripts/games_catalog.py --refresh and commit it') { Ok 'game catalog: up to date' }
# 3DECKER-NX: the notes players read (docs/release-notes-template.md): no other app names, internal switch names, hashes, source file names or code
# spans, and a summary of 500 characters at most. The changelog's entry always; the -Notes file too when publishing, before anything is built
cmd /c "`"$py`" -I tools/release/lint_notes.py --version $Version 2>&1"
if (Check ($LASTEXITCODE -ne 0) "the changelog's $Version notes do not pass tools/release/lint_notes.py (FAIL lines above)") { Ok "changelog notes: lint_notes.py passes" }
if ($Publish) {
  if (-not $Notes -or -not (Test-Path $Notes)) { Fail 'give -Notes <file> with the release notes' }
  cmd /c "`"$py`" -I tools/release/lint_notes.py `"$((Resolve-Path $Notes).Path)`" 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail "the release notes $Notes do not pass tools/release/lint_notes.py (FAIL lines above)" }
  Ok "release notes: lint_notes.py passes"
}
# 3DECKER-NX: a player asked for the full list of the games each version adds: the notes end with it, made from the profiles (added_games.py), or nothing is published
if ($Publish -or ($Notes -and (Test-Path $Notes))) {
  cmd /c "`"$py`" -I tools/release/added_games.py check `"$((Resolve-Path $Notes).Path)`" --version $Version 2>&1"
  if (Check ($LASTEXITCODE -ne 0) "the release notes lack the list of the games $Version adds, or it is not this commit's (tools/release/added_games.py, above)") { Ok 'release notes: the list of added games is right' }
} else { Write-Host "  before -Publish: python -I tools/release/added_games.py write <notes file> --version $Version (the list of the games it adds)" -ForegroundColor Yellow }
$forms = Get-Content (Join-Path $root '.github\ISSUE_TEMPLATE\1_game_problem.yml') -Raw -Encoding UTF8
if ((Check ($forms -notmatch [regex]::Escape("$Version (the newest)")) "the issue forms do not list $Version as the newest") -and $formsOk) { Ok "issue forms list $Version as the newest" }
# 3DECKER-NX: the Switch 2 module is generated (android/s2lib/src, not in git): it must match s2/android/app, or the release ships without a change (1.4.7 did)
if (Test-Path (Join-Path $root 'android\s2lib\src\main\AndroidManifest.xml')) {
  cmd /c "`"$py`" -I android/s2lib/check_s2.py . 2>&1"
  if (Check ($LASTEXITCODE -ne 0) 'the generated Switch 2 module differs from s2/android/app: run python android/s2lib/check_s2.py . --sync (or import_s2.py), then build again') { Ok 'Switch 2 module matches its source' }
}

# ---- 2. Tests
Step 'Tests'
# 3DECKER-NX: these run here, on this PC, before every release: GitHub Actions is not used for this fork's checks (no Actions minutes)
foreach ($t in 'peanuts/tests/test_issue_forms.py', 'peanuts/tests/test_settings_sections.py', 'dm/tools/tests/test_android_exitnotice.py', 'tools/release/test_lint_notes.py', 'tools/release/test_added_games.py', 'tools/release/test_check_engine_notes.py', 'tools/release/test_public_pages.py', 'tools/release/test_make_patches.py', 'tools/release/test_release_list.py', 'peanuts/tests/test_app_update.py', 'peanuts/tests/test_update_states.py', 'tools/compat/test_compat_table.py',
               'peanuts/tests/test_i18n_tables.py', 'peanuts/tests/test_mod_zip_limits.py', 'peanuts/tests/test_mod_author_declines.py', 'peanuts/tests/test_mods_faq.py', 'peanuts/tests/test_mod_list.py', 'peanuts/tests/test_check_untranslated.py', 'peanuts/tests/test_check_sentences.py', 'tools/history/test_history.py', 'tools/parity/test_one_copy.py',
               'dm/tools/tests/test_android_compat_list.py', 'peanuts/tests/test_check_apk_libs.py', 'peanuts/tests/test_check_apk_names.py', 'peanuts/tests/test_core_notices.py', 'dm/tools/tests/test_android_retro_save.py', 'dm/tools/tests/test_android_retro_play.py', 'dm/tools/tests/test_android_nes_snes.py', 'dm/tools/tests/test_android_sega_ps1.py', 'dm/tools/tests/test_android_psp.py', 'dm/tools/tests/test_android_texpacks.py', 'dm/tools/tests/test_android_picture_preset.py', 'dm/tools/tests/test_android_dc.py', 'dm/tools/tests/test_android_small.py', 'dm/tools/tests/test_android_auto_backup.py',
               'dm/tools/tests/test_android_feedback.py', 'dm/tools/tests/test_android_update.py', 'dm/tools/tests/test_android_updatesaves.py') {   # the saves, what a report sends, the updater, the newer Android calls
  $res = cmd /c "`"$py`" -I $t 2>&1"
  if ($LASTEXITCODE -ne 0) { $res | Select-Object -Last 15; Fail "$t failed" }
  Ok $t
}
foreach ($c in 'tools/i18n/check_untranslated.py --baseline tools/i18n/untranslated_baseline.tsv', 'tools/history/history.py check', 'tools/compat/games_list.py check') {
  $res = cmd /c "`"$py`" -I $c 2>&1"
  if ($LASTEXITCODE -ne 0) { $res | Select-Object -Last 15; Fail "$c failed: a new English text without es/pt rows, or a history fragment with an error" }
  Ok $c
}

# 3DECKER-NX: fixes made in one renderer or host copy only: a list to read, never a stop (tools/parity/decided.tsv keeps the answers)
$res = cmd /c "`"$py`" -I tools/parity/one_copy.py 2>&1"
$res | ForEach-Object { Write-Host "  $_" }

# ---- 3. Build and check the APKs
function ApkName($fl) { if ($fl -eq 'standard') { "3decker-nx-$Version.apk" } else { "3decker-nx-$fl-$Version.apk" } }
if (-not $SkipBuild) {
  # 3DECKER-NX: an engine whose AAR or generated module is missing is left out of the APK without an error (android/app/build.gradle, settings.gradle)
  Step 'Engines present'
  foreach ($aar in 'android\gclib\dolphin-gc.aar', 'android\wiiulib\cemu-wiiu.aar', 'android\3dslib\azahar-3ds.aar', 'android\gbalib\libretrodroid.aar', 'android\gbalib\radialgamepad.aar', 'android\gbalib\gba-mgba.aar', 'android\ndslib\nds-melonds.aar',
                    'android\n64lib\libretrodroid-vulkan.aar', 'android\n64lib\n64-mupen64plus.aar', 'android\neslib\nes-nestopia.aar', 'android\neslib\snes-supafaust.aar',
                    'android\segalib\sega-blastem.aar', 'android\ps1lib\ps1-swanstation.aar', 'android\psplib\psp-ppsspp.aar', 'android\dclib\dc-flycast.aar', 'android\smalllib\small-consoles.aar') {   # 3DECKER-NX: Game Boy's three (android/gbalib/build_gba.ps1), Nintendo DS's (android/ndslib/build_nds.ps1), Nintendo 64's two (android/n64lib/build_n64.ps1), NES's and Super Nintendo's (android/neslib/build_nes.ps1), Sega's (android/segalib/build_sega.ps1), PlayStation's (android/ps1lib/build_ps1.ps1), PSP's (android/psplib/build_psp.ps1), Dreamcast's (android/dclib/build_dc.ps1), the small consoles' (android/smalllib/build_small.ps1)
    if (-not (Test-Path (Join-Path $root $aar))) { Fail "$aar is missing: that engine would be left out of every APK (its README says how to make it)" }
    Ok $aar
  }
  foreach ($l in Get-Content (Join-Path $root 'android\app\new_consoles.tsv') -Encoding utf8) {   # 3DECKER-NX: the consoles shown one at a time: each "yes"
    if ($l -notmatch '^\w+\tyes\t([^\t]+)\t') { continue }
    if (-not (Test-Path (Join-Path $root $Matches[1]))) { Fail "$($Matches[1]) is missing: android/app/new_consoles.tsv shows that console (its README says how to make it)" }
    Ok $Matches[1]
  }
  if (($Flavors -contains 'standard') -and -not (Test-Path (Join-Path $root 'android\s2lib\src\main\AndroidManifest.xml'))) {
    Fail 'android/s2lib is not generated: the standard APK would ship without Switch 2 (python android/s2lib/import_s2.py)'
  }
  # 3DECKER-NX: an engine library built with our patches, when the notes tell what they do (tools/release/engine_patches.tsv)
  cmd /c "`"$py`" -I tools/release/check_engine_notes.py check --version $Version 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail "the notes of $Version tell of a change that is not in an engine's library (above): build it and record it, or take those notes out" }
  Step 'Building the APKs'
  if (-not $PackStage -or -not (Test-Path $PackStage)) { Fail 'give -PackStage (the builder stage folder) or set NX_PACK_STAGE' }
  if (Test-Path $SignFile) {
    foreach ($l in Get-Content $SignFile) { if ($l -match '^(NX_\w+)=(.*)$') { Set-Item "env:$($Matches[1])" $Matches[2] } }
  }
  if (-not $env:NX_SIGN_STORE) { Fail 'no release key: NX_SIGN_STORE, NX_SIGN_ALIAS and NX_SIGN_PASS (or -SignFile)' }
  Push-Location $app
  try {
    foreach ($fl in $Flavors) {
      $flag = if ($fl -eq 'standard') { @() } else { @("-PnxFlavor=$fl") }
      $log = Join-Path $out "build-$fl-$Version.log"
      New-Item -ItemType Directory -Force $out | Out-Null
      Write-Host "  building $fl (log: $log)"
      cmd /c ".\gradlew.bat apk -PnxApp=peanuts -PnxRelease=true -PnxVersion=$Version $($flag -join ' ')$(if ($Pieces -and $fl -eq 'standard') { ' -PnxPieces=true' }) `"-PnxPackStage=$PackStage`" --console=plain > `"$log`" 2>&1"
      if ($LASTEXITCODE -ne 0) { Fail "the $fl build failed: see $log" }
      Ok "$fl built"
    }
  } finally { Pop-Location }
}

Step 'Checking the APKs'
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { Fail 'ANDROID_HOME is not set (the Android SDK, for apksigner and aapt)' }
$bt = Get-ChildItem (Join-Path $sdk 'build-tools') -Directory | Sort-Object { [version]($_.Name -replace '[^\d.].*$', '') } | Select-Object -Last 1
$apksigner = Join-Path $bt.FullName 'apksigner.bat'
$aapt = Join-Path $bt.FullName 'aapt.exe'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$apks = @()
foreach ($fl in $Flavors) {
  $f = Join-Path $out (ApkName $fl)
  if (-not (Test-Path $f)) { Fail "missing $f" }
  $badging = cmd /c "`"$aapt`" dump badging `"$f`" 2>nul" | Select-Object -First 1
  if ($badging -notmatch "package: name='dev\.threedecker\.nx' .*versionName='$([regex]::Escape($Version))'") { Fail "$(Split-Path $f -Leaf): $badging" }
  $certs = cmd /c "`"$apksigner`" verify --print-certs `"$f`" 2>nul"
  if ($LASTEXITCODE -ne 0) { Fail "$(Split-Path $f -Leaf): apksigner verify failed ($LASTEXITCODE): the signature is not valid" }
  $shas = @($certs | Select-String 'certificate SHA-256 digest: (\w+)' | ForEach-Object { $_.Matches.Groups[1].Value.ToLowerInvariant() } | Sort-Object -Unique)
  if ($shas.Count -ne 1) { Fail "$(Split-Path $f -Leaf) has $($shas.Count) signer certificates, not one" }
  if ($shas[0] -ne $CertSha256.ToLowerInvariant()) { Fail "$(Split-Path $f -Leaf) is not signed with the release key (certificate SHA-256 $($shas[0]))" }
  $zip = [System.IO.Compression.ZipFile]::OpenRead($f)
  try {
    $e = $zip.GetEntry('assets/3decker-nx/changelog-versions.md')
    $r = New-Object System.IO.StreamReader($e.Open(), [Text.Encoding]::UTF8); $text = $r.ReadToEnd(); $r.Close()
  } finally { $zip.Dispose() }
  if ($text -notmatch [regex]::Escape($head.Value)) { Fail "$(Split-Path $f -Leaf) does not carry the changelog's $Version entry: build it again" }
  # 3DECKER-NX: every engine's native libraries, and no dead bytes from an earlier output file
  cmd /c "`"$py`" -I tools/release/check_apk_libs.py `"$f`" $fl 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail "$(Split-Path $f -Leaf) lacks an engine's native libraries (above)" }
  cmd /c "`"$py`" -I tools/release/check_engine_notes.py check --version $Version `"$f`" 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail "$(Split-Path $f -Leaf) does not carry an engine's library that the notes of $Version tell of (above)" }
  cmd /c "`"$py`" -I peanuts/scripts/check-apk-holes.py `"$f`" 2>&1" | Select-Object -Last 3
  if ($LASTEXITCODE -ne 0) { Fail "$(Split-Path $f -Leaf) has dead bytes between its entries (above): build it again from a clean output" }
  cmd /c "`"$py`" -I tools/release/check_apk_names.py `"$f`" 2>&1"
  if ($LASTEXITCODE -ne 0) { Fail "$(Split-Path $f -Leaf) tells who built it (above): build that file with neutral paths, or run tools/release/neutral_paths.py on it" }
  $mb = [Math]::Round((Get-Item $f).Length / 1MB)
  Ok "$(Split-Path $f -Leaf): $Version, release key, changelog, engines, $mb MB"
  $apks += $f
}

# 3DECKER-NX: the small updates (only what changed since each of the last -PatchVersions versions). Extra: whatever fails here is said and the release goes on, the app then downloads the whole APK
$patches = @()
Step 'Small updates'
$keep = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
try {
  $po = Join-Path $out "patches-$Version"
  $pa = @('-u', '-I', 'tools/release/make_patches.py', 'release', '--version', $Version, '--repo', $Repo, '--cache', $PatchCache, '--out', $po, '--last', $PatchVersions)
  if ($Bsdiff) { $pa += @('--bsdiff', $Bsdiff) }
  & $py @pa @apks 2>&1 | ForEach-Object { Write-Host "$_" }
  if ($LASTEXITCODE -in 0, 3) { $patches = @(Get-Content (Join-Path $po 'patches.txt') -ErrorAction Stop | Where-Object { $_ } | ForEach-Object { Join-Path $po $_ }) }
  if ($LASTEXITCODE -ne 0) { Write-Host "  some are missing (above): the release goes on, and those players download the whole APK" -ForegroundColor Yellow }
} catch { $patches = @(); Write-Host "  none: $_" -ForegroundColor Yellow }
$ErrorActionPreference = $keep

# 3DECKER-NX: the consoles as pieces. Not an extra: an app that offers to choose consoles needs them, so a piece that is not made stops the release before anything is public
$pieceFiles = @()
if ($Pieces) {
  Step 'Consoles as pieces'
  if (-not $env:NX_SIGN_STORE) { Fail 'no release key for the pieces: NX_SIGN_STORE, NX_SIGN_ALIAS and NX_SIGN_PASS (or -SignFile)' }
  $pd = Join-Path $out "pieces-$Version"
  if (Test-Path $pd) { Remove-Item -Recurse -Force $pd }
  & $py -u -I tools/release/cut_pieces.py $apks[0] $pd --name "3decker-nx-$Version" --sdk $sdk --ks $env:NX_SIGN_STORE --alias $env:NX_SIGN_ALIAS --pass-env NX_SIGN_PASS
  if ($LASTEXITCODE -ne 0) { Fail 'the pieces were not made (above)' }
  $pieceFiles = @(Get-ChildItem $pd -Filter '*.split' | ForEach-Object FullName)
  $pa = @('-u', '-I', 'tools/release/make_piece_patches.py', '--version', $Version, '--full', $apks[0], '--pieces', $pd)
  if ($Bsdiff) { $pa += @('--bsdiff', $Bsdiff) }
  foreach ($d in Get-ChildItem $out -Directory -Filter 'pieces-*' | Where-Object { $_.Name -match '^pieces-(\d+\.\d+\.\d+)$' -and [version]$Matches[1] -lt [version]$Version } | Sort-Object { [version]$_.Name.Substring(7) } | Select-Object -Last $PatchVersions) { $pa += @('--before', "$($d.Name.Substring(7))=$($d.FullName)") }
  & $py @pa
  if ($LASTEXITCODE -notin 0, 3) { Fail 'the small updates of the pieces were not made (above)' }
  $patches += @(Get-Content (Join-Path $pd 'patches.txt') | Where-Object { $_ } | ForEach-Object { Join-Path $pd $_ })
  Ok "$($pieceFiles.Count) pieces"
}

# 3DECKER-NX: every installed app stops finding updates when the list of releases passes 4 MB, and each file of a release is in it: nothing goes public that brings it near
Step 'The list of releases that the apps read'
$la = @('-u', '-I', 'tools/release/release_list.py', '--repo', $Repo)
if ($Notes -and (Test-Path $Notes)) { $la += @('--notes', $Notes) }
$la += @('--files') + @($apks + $pieceFiles + $patches | ForEach-Object { Split-Path $_ -Leaf })
& $py @la
if ($LASTEXITCODE -ne 0) { Fail 'the list of releases would be too large, or it could not be read (above)' }

if (-not $Publish) {
  Write-Host "`nDry run done: everything checks out. Nothing was tagged, pushed or uploaded. Add -Publish -Notes <file> to publish $Version." -ForegroundColor Yellow
  exit 0
}

# ---- 4. Tag and push (code and release together)
Step "Publishing $Version"
if (-not $Notes -or -not (Test-Path $Notes)) { Fail 'give -Notes <file> with the release notes' }
$branch = git rev-parse --abbrev-ref HEAD
Run git @('tag', $tag)
Ok "tag $tag"
Run git @('push', 'private', 'HEAD:main', 'HEAD:3decker-nx', $tag)
Ok 'pushed to the private repo'
Run git @('push', 'origin', 'HEAD:main', 'HEAD:3decker-nx', $tag)
Ok 'pushed to the public repo'

# ---- 5. The release: the standard APK first
$kind = if ($Beta) { @('--prerelease', '--latest=false') } else { @('--latest') }   # 3DECKER-NX: a beta is a pre-release, and the latest stays the last stable one
Run gh (@('release', 'create', $tag, $apks[0], '--repo', $Repo, '--title', $(if ($Beta) { "3decker-NX $Version (beta)" } else { "3decker-NX $Version" }), '--notes-file', $Notes, '--target', 'main') + $kind)
Ok "release $tag with $(Split-Path $apks[0] -Leaf)"
foreach ($f in @($apks | Select-Object -Skip 1) + $pieceFiles) {
  Run gh @('release', 'upload', $tag, $f, '--repo', $Repo)
  Ok "uploaded $(Split-Path $f -Leaf)"
}
$latest = gh api "repos/$Repo/releases/latest" --jq '.tag_name'
if ($Beta) {
  if ($latest -eq $tag) { Fail "GitHub calls the beta $tag the latest release" }
  if ((gh release view $tag --repo $Repo --json isPrerelease --jq '.isPrerelease') -ne 'true') { Fail "$tag is not marked a pre-release" }
} elseif ($latest -ne $tag) { Fail "GitHub's latest release is $latest, not $tag" }
$names = (gh release view $tag --repo $Repo --json assets --jq '.assets[].name') -join ','   # one name a line: Windows PowerShell 5.1 strips the quotes inside a native argument (join(",") reached jq as join(,))
foreach ($f in $apks + $pieceFiles) { if ($names -notmatch [regex]::Escape((Split-Path $f -Leaf))) { Fail "the release lacks $(Split-Path $f -Leaf)" } }
Ok $(if ($Beta) { "GitHub: $tag is a beta (pre-release), with $($apks.Count) APKs; promote it later with -Promote" } else { "GitHub: $tag is the latest release, with $($apks.Count) APKs" })
Write-Host "`n$Version is published (branch $branch)." -ForegroundColor Green

# 3DECKER-NX: the small updates after the APKs; one that does not go up is left out, never a stop: the release is out
if ($patches.Count) {
  Step 'Uploading the small updates'
  $keep = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  foreach ($f in $patches) {
    try {
      & gh release upload $tag $f --repo $Repo --clobber 2>&1 | ForEach-Object { Write-Host "$_" }
      if ($LASTEXITCODE -eq 0) { Ok "uploaded $(Split-Path $f -Leaf)" } else { Write-Host "  not uploaded: $(Split-Path $f -Leaf). Again: gh release upload $tag `"$f`" --repo $Repo --clobber" -ForegroundColor Yellow }
    } catch { Write-Host "  not uploaded: $(Split-Path $f -Leaf): $_" -ForegroundColor Yellow }
  }
  $ErrorActionPreference = $keep
}

# 3DECKER-NX: the small updates of older releases bring nobody up to date and weigh in the list every app reads (release_list.py): with the new release out and checked above, they are listed and then go (not with -KeepOldPatches).
# Only the .patch files that --old names, never an APK, a .split, notes or a tag; the list is printed first. One that does not go is tried again at the next release
if ($Pieces) {
  Step 'Small updates of older releases'
  $keep = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  $old = @(& $py -u -I tools/release/release_list.py --repo $Repo --old | Where-Object { $_ })
  if ($LASTEXITCODE -ne 0) { Write-Host '  the list could not be read: nothing was removed' -ForegroundColor Yellow; $old = @() }
  $old | ForEach-Object { Write-Host "  $_" }
  if ($old.Count -and $KeepOldPatches) { Write-Host '  only listed: nothing was removed (-KeepOldPatches)' -ForegroundColor Yellow }
  if (-not $KeepOldPatches) { foreach ($l in $old) {
    $t, $f = $l -split "`t"
    if ($t -eq $tag -or $t -notmatch '^v\d+\.\d+\.\d+' -or $f -notmatch '^update-[\w.-]+\.patch$') { Write-Host "  left: $l" -ForegroundColor Yellow; continue }
    & gh release delete-asset $t $f --repo $Repo --yes 2>&1 | ForEach-Object { Write-Host "$_" }
    if ($LASTEXITCODE -ne 0) { Write-Host "  not removed: $t $f" -ForegroundColor Yellow }
  } }
  Ok "$($old.Count) listed"
  $ErrorActionPreference = $keep
}

# ---- 6. The public pages: last, so nothing here can stop a release that is out
Step 'Download page and compatibility list'
if ($Beta) { Write-Host '  a beta: they stay on the last stable version (-Promote updates them)' }
else { Publish-Pages }
exit 0
