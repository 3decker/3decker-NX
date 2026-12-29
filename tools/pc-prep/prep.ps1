<#
3decker-NX: prepare a game on a Windows PC (rewrite its code and build its shader library: "the pack") with the tools of the 3decker-NX APK you have installed,
so the phone takes the pack as one of its own. See README.md.

  .\prep.ps1 -Game <game.nup | plaintext .nsp | dump folder> (-Apk <3decker-nx.apk> | -FromPhone) [-TitleId <id>] [-Out <folder>] [-Push] [-DryRun]

  -Game       the game: a .nup, a plaintext NSP, or a dump folder (base/, updates/<version>/). Retail (encrypted) NSP and XCI files are not read here.
  -Apk        the 3decker-NX APK whose tools make the pack: the same version as the one on your phone.
  -FromPhone  copy the installed APK from the phone (adb, read only) instead of -Apk.
  -AppId      the app's package (default dev.threedecker.nx).
  -TitleId    the title to prepare when it cannot be found from the game (a collection's member).
  -Out        the pack folder (default <Root>\packs\<title ID>). Its work folder is <Out>\..\<title ID>-work.
  -Root       where tools, packs and logs go (default: a 3decker-pc folder at the root of the game's drive, e.g. E:\3decker-pc for a game on E:; it keeps the game's link
              a hard link and needs a few GB per pack).
  -Push       copy the pack to the phone afterwards (adb), where the app looks for it. With -PushOnly: only that, for a pack made before.
  -DryRun     with -Push: print the adb commands, change nothing on the phone.
  -CodeOnly   the pack without its shader library (the code only): for a game whose shaders cannot be split on Windows (Oodle); the phone builds them.
  -Shards, -Threads, -J  how the shader translation is spread (default: auto; 6 threads a shard; -J = logical CPUs - 4).
  -RewriteJ   how many modules are rewritten at once (default 6; each may hold several GB).
  -Adb, -Dotnet, -Translators  for the Windows program (tools/pc-app), which brings its own: adb.exe, the folder of dotnet.exe, and a folder of translators built
              before (<tree digest>\dmsh_xlate.exe). With -Translators the .NET 10 runtime is enough: nothing is built here.
#>
param(
    [Parameter(Mandatory)] [string]$Game,
    [string]$Apk,
    [switch]$FromPhone,
    [string]$AppId = 'dev.threedecker.nx',
    [string]$TitleId,
    [string]$Out,
    [string]$Root,
    [switch]$Push,
    [switch]$PushOnly,
    [switch]$DryRun,
    [switch]$CodeOnly,
    [switch]$Force,
    [string]$Shards = 'auto',
    [int]$Threads = 6,
    [int]$J = 0,
    [string]$Python,
    [string]$SpirvVal,
    [int]$RewriteJ = 6,
    [string]$Adb,
    [string]$Dotnet,
    [string]$Translators
)
$ErrorActionPreference = 'Continue'   # (Windows PowerShell 5.1 turns a native tool's stderr line into an error; failures are checked by exit codes here)
$here = $PSScriptRoot
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { }   # names with accents, to and from the tools and a program that reads this output
# ($adb and -Adb are one variable: PowerShell's names have no case)
if (-not $adb) { $adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe' }
if (-not (Test-Path -LiteralPath $adb)) { $c = Get-Command adb -ErrorAction SilentlyContinue; if ($c) { $adb = $c.Source } }
# The work folder: on the game's own drive unless -Root says otherwise (a hard link to the game needs the same drive, and that drive holds games, so it has room)
if (-not $Root) {
    $drive = $null
    try { $drive = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Game)) } catch { }
    if (-not $drive -or -not (Test-Path $drive)) { $drive = [IO.Path]::GetPathRoot($here) }
    $Root = Join-Path $drive '3decker-pc'
}
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
New-Item -ItemType Directory -Force "$Root\logs" | Out-Null
$script:log = "$Root\logs\prep-$stamp.log"

function Say([string]$text) { Write-Host $text; Add-Content -Path $script:log -Value $text -Encoding UTF8 }
function Stop-Prep([string]$text) { Say "[RED] $text"; Say "log: $script:log"; exit 1 }

# ---- the PC's tools: Python 3.14, the .NET 10 SDK, SPIRV-Tools ----
function Find-Python {
    if ($Python) { return $Python }
    $cands = @()
    $pyl = Get-Command py -ErrorAction SilentlyContinue
    if ($pyl) { try { $p = (& $pyl.Source -3.14 -c 'import sys; print(sys.executable)' 2>$null); if ($LASTEXITCODE -eq 0 -and $p) { $cands += $p.Trim() } } catch {} }
    $cands += Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'
    $cands += 'C:\Program Files\Python314\python.exe'
    $pc = Get-Command python -ErrorAction SilentlyContinue
    if ($pc) { $cands += $pc.Source }
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c)) {
            $v = & $c -c 'import sys; print(sys.version_info[0] * 100 + sys.version_info[1])' 2>$null   # (no quotes inside: PowerShell 5.1 drops them on the way to a program)
            if ("$v".Trim() -eq '314') { return $c }
        }
    }
    return $null
}
$py = Find-Python
if (-not $py) { Stop-Prep 'Python 3.14 was not found. Install it from python.org (Windows installer, 64-bit), then run this again.' }

$dotnetDir = 'C:\Program Files\dotnet'
if ($Dotnet) { $dotnetDir = $Dotnet; $env:DOTNET_ROOT = $Dotnet; $env:DOTNET_MULTILEVEL_LOOKUP = '0' }
if (-not (Test-Path "$dotnetDir\dotnet.exe")) { $d = Get-Command dotnet -ErrorAction SilentlyContinue; if ($d) { $dotnetDir = Split-Path $d.Source } }
if (-not (Test-Path "$dotnetDir\dotnet.exe")) { Stop-Prep '.NET was not found. Install the .NET 10 SDK (winget install Microsoft.DotNet.SDK.10), then run this again.' }
$sdks = & "$dotnetDir\dotnet.exe" --list-sdks 2>$null
if (-not $Translators -and -not ($sdks | Where-Object { $_ -match '^10\.' })) { Stop-Prep 'The .NET 10 SDK is missing (the runtime alone cannot build the shader translator). Install it: winget install Microsoft.DotNet.SDK.10' }

if (-not $SpirvVal) {
    if ($env:SPIRV_VAL -and (Test-Path $env:SPIRV_VAL)) { $SpirvVal = $env:SPIRV_VAL }
    else {
        $c = Get-Command spirv-val -ErrorAction SilentlyContinue
        if ($c) { $SpirvVal = $c.Source }
        else {
            # 3decker-pc\spirv-tools on this run's work drive first, then on every other drive (a game on C: with the tools put on D: before)
            $roots = @("$Root\spirv-tools") + @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue | Where-Object { $_.Root } | ForEach-Object { Join-Path $_.Root '3decker-pc\spirv-tools' })
            foreach ($r in $roots) {
                if (-not (Test-Path $r)) { continue }
                $f = Get-ChildItem $r -Recurse -Filter spirv-val.exe -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($f) { $SpirvVal = $f.FullName; break }
            }
        }
        if (-not $SpirvVal -and $env:VULKAN_SDK -and (Test-Path "$env:VULKAN_SDK\Bin\spirv-val.exe")) { $SpirvVal = "$env:VULKAN_SDK\Bin\spirv-val.exe" }
        # the Vulkan SDK's default folder, newest first: found even in a terminal opened before the SDK was installed (VULKAN_SDK not set there yet)
        if (-not $SpirvVal -and (Test-Path 'C:\VulkanSDK')) {
            $f = Get-ChildItem 'C:\VulkanSDK' -Directory -ErrorAction SilentlyContinue | Sort-Object { try { [version]$_.Name } catch { [version]'0.0' } } -Descending |
                ForEach-Object { Join-Path $_.FullName 'Bin\spirv-val.exe' } | Where-Object { Test-Path $_ } | Select-Object -First 1
            if ($f) { $SpirvVal = $f }
        }
    }
}
if (-not $CodeOnly -and -not $PushOnly -and -not $SpirvVal) { Stop-Prep "spirv-val.exe (SPIRV-Tools) was not found. Install the Vulkan SDK (vulkan.lunarg.com), or put SPIRV-Tools' bin folder in $Root\spirv-tools, or give its path with -SpirvVal, then run this again." }

function Invoke-Py([string[]]$a) {
    # pc_tools.py: progress lines, then one JSON line
    $outp = & $py -u "$here\pc_tools.py" @a 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $json = $null
    foreach ($l in $outp) {
        if ($l.StartsWith('{')) { $json = $l } else { Say $l }
    }
    if ($code -ne 0) {
        if ($json) { return ($json | ConvertFrom-Json) }
        Stop-Prep "pc_tools.py $($a[0]) failed (exit $code)"
    }
    return ($json | ConvertFrom-Json)
}

function Invoke-Adb([string[]]$a, [switch]$Write) {
    $shown = 'adb ' + (($a | ForEach-Object { if ($_ -match '[\s;&|]') { '"' + $_ + '"' } else { $_ } }) -join ' ')
    if ($Write -and $DryRun) { Say "  (dry run) $shown"; return @() }
    if ($Write) { Say "  $shown" }
    $r = & $adb @a 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { if ($Write) { Stop-Prep "adb failed: $shown`n$($r -join "`n")" } }
    return $r
}

function Get-Device {
    if (-not (Test-Path $adb)) { return $null }
    $lines = & $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -match '\tdevice$' }
    return @($lines).Count
}

Say "== 3decker-NX PC prepare, $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Say "python $py; dotnet $dotnetDir; spirv-val $SpirvVal"

# ---- the APK: given, or the one installed on the phone (read only) ----
if ($FromPhone) {
    if (-not (Test-Path $adb)) { Stop-Prep 'adb was not found (Android SDK platform-tools). Install it, or give the APK with -Apk.' }
    if ((Get-Device) -ne 1) { Stop-Prep 'Connect exactly one phone with USB debugging on (adb devices lists none or several).' }
    $paths = Invoke-Adb @('shell', 'pm', 'path', $AppId) | Where-Object { $_ -like 'package:*' } | ForEach-Object { $_.Substring(8).Trim() }
    $base = $paths | Where-Object { $_ -like '*base.apk' } | Select-Object -First 1
    if (-not $base) { Stop-Prep "$AppId is not installed on the phone." }
    New-Item -ItemType Directory -Force "$Root\apks" | Out-Null
    $Apk = "$Root\apks\$AppId-$stamp.apk"
    Say "copying the installed APK from the phone ($base) ..."
    & $adb pull $base $Apk 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Apk)) { Stop-Prep "adb pull of $base failed." }
}
if (-not $Apk) { Stop-Prep 'Give the 3decker-NX APK with -Apk <file>, or -FromPhone to take the one installed on the phone.' }
if (-not (Test-Path -LiteralPath $Apk)) { Stop-Prep "No such APK: $Apk" }
$Apk = (Resolve-Path -LiteralPath $Apk).Path
$facts = Invoke-Py @('apk', $Apk, $Root)
if (-not $facts.sides) { Stop-Prep "$Apk is not a 3decker-NX APK with pack tools." }
Say "APK $($facts.app_id) $($facts.version) ($Apk)"

if (-not $PSBoundParameters.ContainsKey('AppId') -and $facts.app_id) { $AppId = $facts.app_id }   # the pack goes to the app this APK is

# ---- the game: its title and which side of the app runs it ----
if (-not (Test-Path -LiteralPath $Game)) { Stop-Prep "No such game file or folder: $Game" }
$Game = (Resolve-Path -LiteralPath $Game).Path
$s1 = $facts.sides.s1.tools; $s2 = ''
if ($facts.sides.s2) { $s2 = $facts.sides.s2.tools }
$t = Invoke-Py @('title', $Game, $s1, $s2)
if ($t.ok -eq $null -and -not $t.title) { Stop-Prep "The game's title could not be read." }
$title = $t.title; $side = $t.side; $program = [int]$t.program
if ($TitleId) {
    $TitleId = $TitleId.ToUpper()
    $side = $null
    if (Test-Path -LiteralPath "$s1\dm\games\$TitleId\game.tsv") { $side = 's1' } elseif ($s2 -and (Test-Path -LiteralPath "$s2\dm\games\$TitleId\game.tsv")) { $side = 's2' }
    if ($TitleId -ne $title) {
        if ($t.members -contains $TitleId) { $program = [Convert]::ToInt32($TitleId.Substring(15, 1), 16) }
        else { Say "note: the game reads as $title; preparing $TitleId as asked" }
    }
    $title = $TitleId
}
if (-not $side) {
    if ($title.StartsWith('04') -and -not $s2) { Stop-Prep "$title is a Switch 2 game, and this APK has no Switch 2 side." }
    Stop-Prep "This app version ($($facts.version)) has no profile for $title, so it cannot run this game: a pack made for it would not be used."
}
$sf = $facts.sides.$side
$tools = $sf.tools
$sideName = 'Switch 1 (3decker-NX engine)'
if ($side -eq 's2') { $sideName = 'Switch 2 (Asterwake engine)' }
$prof = Invoke-Py @('profile', $tools, $title)
if ($prof.tables_from_dump) {
    Stop-Prep "$($prof.name) gets its shader list from your own copy of the game, and only the phone does that for now: prepare it in the app."
}
if ($prof.runtime_shaders -and -not $CodeOnly -and -not $PushOnly) {   # known before the work: the pack would stop at its shaders, minutes later
    Stop-Prep "$($prof.name) makes shaders with its own compiler while it runs, and only the phone can save them: the PC cannot build this game's shaders. Run again with -CodeOnly (the code rewrite works), copy it to the phone, and let the phone build the shaders."
}
Say "game $title $($prof.name)$(if ($program) { ", program $program" }) -> $sideName tools $([IO.Path]::GetFileName($tools)), shader library v-$($sf.NX_DMSH_VK_CHAIN)"
if (-not $Out) { $Out = "$Root\packs\$title" }
$Out = [IO.Path]::GetFullPath($Out)

# ---- -Push: where the app reads the packs from (AppStorage.packs: files/packs; the Switch 2 side's S2Dirs: files/s2/packs) ----
function Push-Pack {
    if (-not (Test-Path -LiteralPath "$Out\pack.tsv")) { Stop-Prep "$Out has no pack.tsv: nothing to copy." }
    $dest = "/sdcard/Android/data/$AppId/files"
    if ($side -eq 's2') { $dest += '/s2' }
    $dest += '/packs'
    $target = "$dest/$title"
    Say "== copy to the phone: $target"
    $n = Get-Device
    if ($n -ne 1) {
        if (-not $DryRun) { Stop-Prep 'Connect exactly one phone with USB debugging on (adb devices lists none or several).' }
        Say '  (dry run: no phone connected; the checks of the installed app are skipped)'
    } else {
        $inst = Invoke-Adb @('shell', 'pm', 'path', $AppId) | Where-Object { $_ -like 'package:*' }
        if (-not $inst) { Stop-Prep "$AppId is not installed on the phone." }
        $ver = (Invoke-Adb @('shell', 'dumpsys', 'package', $AppId) | Where-Object { $_ -match 'versionName=' } | Select-Object -First 1) -replace '.*versionName=', ''
        $ver = "$ver".Trim()
        if ($ver -ne $facts.version) {
            $msg = "The phone has $AppId $ver, the pack was made with the tools of $($facts.version): the phone would not take it as its own."
            if (-not $Force) { Stop-Prep "$msg Prepare again with -FromPhone (or -Force to copy anyway)." } else { Say "[RED] $msg (copied anyway: -Force)" }
        }
        $free = Invoke-Adb @('shell', 'df', '-k', '/sdcard') | Select-Object -Last 1
        Say "  phone storage: $free"
    }
    Say '  Close the game on the phone first (the app may hold the old pack open).'
    Invoke-Adb @('shell', "mkdir -p '$dest' && rm -rf '$target.partial'") -Write | Out-Null
    Invoke-Adb @('push', $Out, "$target.partial") -Write | Out-Null
    # the app's own swap (PackZip.swapIn): the old pack aside as <id>.replaced, the new one in, the old one removed; PackZip.recover puts it back after a stop between
    Invoke-Adb @('shell', "if [ -d '$target' ]; then rm -rf '$target.replaced' && mv '$target' '$target.replaced'; fi && mv '$target.partial' '$target' && rm -rf '$target.replaced'") -Write | Out-Null
    if ($DryRun) { Say '== dry run: nothing was copied' } else { Say "== copied: open 3decker-NX; the game's card uses the pack (no Prepare needed)." }
}

if ($PushOnly) { Push-Pack; exit 0 }

# ---- the PC setup of these tools (once per tools version) ----
$env:PATH = "$dotnetDir;$(if ($SpirvVal) { Split-Path $SpirvVal });$(Split-Path $py);$env:PATH"
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'; $env:DOTNET_NOLOGO = '1'
$setup = @('setup', $tools, $sf.lib, "$here\ryujinx-extra")
if ($Translators) { $setup += $Translators }
$st = Invoke-Py $setup
Say "translator: built from tree $($st.tree) (the APK's libdmsh_xlate embeds the same), source $($st.xlate_source)"

if ($prof.unreal) { Say "note: $($prof.name) keeps its shaders in Unreal paks. If they are Oodle-compressed, the shader split cannot run on Windows (no Oodle decoder for Windows): then use -CodeOnly here and let the phone build the shaders." }

# ---- the pack: the APK's own pack_android.py ----
if ($J -le 0) { $J = [Math]::Max(2, [Environment]::ProcessorCount - 4) }
$env:AW_PC_TREE = $st.tree
$env:XLATE = $st.xlate
if ($SpirvVal) { $env:SPIRV_VAL = $SpirvVal }
$env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'
$env:DM_REWRITE_J = "$RewriteJ"                       # each rewrite worker holds the whole analysis: more ran out of 32 GB on a 105 MB main
$env:DM_PACKER_COMMIT = $sf.NX_COMMIT          # pack.tsv's packer row: the APK's commit, as the phone writes it
$env:DM_SPLIT_TARGETED = '1'                   # the phone's targeted split (only the files the profile's map names, when the build is the profile's)
$env:DMSH_VK_REQUIRE_ALL = '1'                 # as the phone: no library unless every shader built
$env:GIT_CEILING_DIRECTORIES = Split-Path $tools
$madeBy = "app $($sf.VERSION_NAME)"
# pack_android.py keeps its work (the shader split, the library cache, collected NROs) in <title ID>-work beside the game. So the game is given to it through a link
# in <Root>\games (a hard link for a file on the same drive, else a symbolic link; a junction for a folder), under its own name (pack.tsv names the .nup file):
# nothing is written beside the game itself
$gameArg = $Game
$linkDir = "$Root\games"
New-Item -ItemType Directory -Force $linkDir | Out-Null
$link = Join-Path $linkDir ([IO.Path]::GetFileName($Game))
if ((Test-Path -LiteralPath $link) -and -not ((Get-Item -LiteralPath $link).Attributes -band [IO.FileAttributes]::ReparsePoint) -and (Test-Path -LiteralPath $Game -PathType Leaf)) {
    if ((Get-Item -LiteralPath $link).Length -ne (Get-Item -LiteralPath $Game).Length) { Remove-Item -LiteralPath $link -Force }   # a hard link of another file of that name
}
if ((Test-Path -LiteralPath $link) -and ((Get-Item -LiteralPath $link).Attributes -band [IO.FileAttributes]::ReparsePoint) -and ("$((Get-Item -LiteralPath $link).Target)" -ne $Game)) {
    cmd /c rmdir "$link" 2>&1 | Out-Null; cmd /c del "$link" 2>&1 | Out-Null   # a link of that name to another game (removes the link only)
}
if (Test-Path -LiteralPath $link) { $gameArg = $link }
elseif (Test-Path -LiteralPath $Game -PathType Container) {
    cmd /c mklink /J "$link" "$Game" 2>&1 | Out-Null   # (mklink: New-Item takes a [ in the target for a wildcard)
    if (Test-Path -LiteralPath $link) { $gameArg = $link }
} else {
    if ([IO.Path]::GetPathRoot($Game) -eq [IO.Path]::GetPathRoot($linkDir)) { cmd /c mklink /H "$link" "$Game" 2>&1 | Out-Null }
    if (-not (Test-Path -LiteralPath $link)) { cmd /c mklink "$link" "$Game" 2>&1 | Out-Null }
    if (Test-Path -LiteralPath $link) { $gameArg = $link }
}
if ($gameArg -eq $Game) { Say "note: no link to the game could be made in ${linkDir}, so the tools' work folder goes beside the game ($([IO.Path]::GetDirectoryName($Game))\$title-work)" }
$packArgs = @("$here\pack_fast.py", $tools, $Shards, "$Threads", $gameArg, '--out', $Out, '-J', "$J", '--shader-python', $py, '--made-by', $madeBy)
if ($program -gt 0) { $packArgs += @('--program', "$program") }
if ($CodeOnly) { $packArgs += '--no-shaders' }   # a whole pack (pack.tsv, the code) without the shader library: the phone's Prepare builds that
$runLog = "$Root\logs\$title-$stamp.log"
$errLog = "$Root\logs\$title-$stamp.err.log"
$quoted = ($packArgs | ForEach-Object { '"' + $_ + '"' }) -join ' '
Say "pack -> $Out"
Say "log  -> $runLog"
$t0 = Get-Date
$p = Start-Process -FilePath $py -ArgumentList "-u $quoted" -WorkingDirectory $tools -NoNewWindow -PassThru -RedirectStandardOutput $runLog -RedirectStandardError $errLog
$null = $p.Handle   # (without a handle taken now, ExitCode reads empty after the exit)
$last = ''
while (-not $p.HasExited) {
    $null = $p.WaitForExit(20000)
    $tail = Get-Content $runLog -Tail 1 -Encoding UTF8 -ErrorAction SilentlyContinue
    if ($tail -and $tail -ne $last) { Write-Host ("  [{0:mm\:ss}] {1}" -f ((Get-Date) - $t0), ("$tail".Substring(0, [Math]::Min(150, "$tail".Length)))); $last = $tail }
}
$p.WaitForExit()
$code = $p.ExitCode
$mins = [Math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
if ((Test-Path $errLog) -and (Get-Item $errLog).Length -gt 0) { Add-Content $runLog "`n== stderr ==" ; Get-Content $errLog | Add-Content $runLog }
Remove-Item $errLog -ErrorAction SilentlyContinue
if ($code -ne 0) {
    $red = Select-String -Path $runLog -Pattern '\[RED\]' | Select-Object -Last 5 | ForEach-Object { $_.Line }
    foreach ($l in $red) { Say "  $l" }
    if (Select-String -Path $runLog -Pattern 'ooz|Oodle|oodle' -Quiet) {
        Stop-Prep "$($prof.name)'s shaders are Oodle-compressed, and Oodle cannot be decoded on Windows: the PC cannot build this game's shaders. Run again with -CodeOnly (the code rewrite works), copy it to the phone, and let the phone build the shaders."
    }
    Stop-Prep "the pack step stopped after $mins min (exit $code); see $runLog"
}
Say "pack made in $mins min"

# ---- the pack against what this APK asks of a pack ----
if (-not $CodeOnly) {
    $v = Invoke-Py @('verify', $Out, "$Root\apk-facts.json", $side)
    foreach ($l in $v.ok) { Say "  ok   $l" }
    foreach ($l in $v.bad) { Say "  [RED] $l" }
    Say ("pack {0} {1} version {2}: {3:N0} MB" -f $v.title, $v.name, $v.version, ($v.bytes / 1MB))
    if ($v.bad.Count -gt 0) { Stop-Prep 'the pack does not meet this APK''s rules (above).' }
}
Say "== done: $Out ($mins min). Packs hold the game's code and shaders: keep them for yourself, never share them."
Say "log: $script:log, pack log: $runLog"
if ($Push) { Push-Pack }
