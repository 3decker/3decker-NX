# The phone's side of prep.ps1 (-Push, -PushOnly), over adb. Dot-sourced by it: it uses its Say, Stop-Prep, $adb, $DryRun, $Force, $AppId, $facts, $side, $title and $Out.
# peanuts/tests/test_pc_app.py runs this file against a made-up phone. Every shell command is kept simple (one tool, single quotes) for the oldest phones' shells.

function Invoke-Adb([string[]]$a, [switch]$Write, [switch]$Try) {
    # -Write: a command that changes the phone (shown; only shown with -DryRun), and stops this script when it fails, unless -Try ($script:adbOk says how it went)
    $shown = 'adb ' + (($a | ForEach-Object { if ($_ -match '[\s;&|]') { '"' + $_ + '"' } else { $_ } }) -join ' ')
    $script:adbOk = $true
    if ($Write -and $DryRun) { Say "  (dry run) $shown"; return @() }
    if ($Write) { Say "  $shown" }
    $r = & $adb @a 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { $script:adbOk = $false; if ($Write -and -not $Try) { Stop-Prep "adb failed: $shown`n$($r -join "`n")" }; if ($Write -and $r) { Say "  $($r -join "`n  ")" } }
    return $r
}

function Get-Device {
    if (-not (Test-Path $adb)) { return $null }
    $lines = & $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -match '\tdevice$' }
    return @($lines).Count
}

function Test-Phone([string]$path) {
    # whether path is on the phone; no answer is not a "no"
    if ($DryRun) { return $false }
    $r = @(Invoke-Adb @('shell', "if [ -e '$path' ]; then echo there; else echo none; fi")) -join "`n"
    if ($r -match '(?m)^there\s*$') { return $true }
    if ($r -match '(?m)^none\s*$') { return $false }
    Stop-Prep "adb failed: looking for $path`n$r"
}

function Clear-Left([string]$path) {
    # Frees <packs>/<title ID>.partial or .replaced, names only this swap and the app's own (PackZip) use. What the app wrote inside may not be ours to delete: such a
    # rest is given another name, <title ID>.<1-9>.replaced, so that it is in nobody's way; it is tried again at the next copy, and the app's Storage lists it
    if (-not (Test-Phone $path)) { return }
    Invoke-Adb @('shell', "rm -rf '$path'") -Write -Try | Out-Null
    if (-not (Test-Phone $path)) { return }
    foreach ($n in 1..9) {
        if (Test-Phone "$target.$n.replaced") { continue }
        Invoke-Adb @('shell', "mv '$path' '$target.$n.replaced'") -Write -Try | Out-Null
        if (-not (Test-Phone $path)) { return }
        break
    }
    Stop-Prep "$path is left from an earlier copy and could not be deleted or renamed."
}

function Get-Owners([string]$command) {
    # each path's owner, mode and name; empty when this phone's tools do not say
    Invoke-Adb @('shell', $command) | ForEach-Object { if ($_ -match '^(\d+) ([-dl])[-rwxsStT]{6}([-r])([-w])([-xtT]) (.+?)\s*$') {
        [pscustomobject]@{ Owner = $Matches[1]; Dir = $Matches[2] -eq 'd'; Read = $Matches[3] -eq 'r'; Write = $Matches[4] -eq 'w'; Enter = $Matches[5] -cin 'x', 't'; Path = $Matches[6] } } }
}

function Open-ToApp([string]$new, [string[]]$above, [string]$files) {
    # What adb writes belongs to the phone's shell user, and on many phones the app is then shut out of it ("has no pack.tsv"). So what was copied is opened to "others":
    # folders to enter and write (the app builds its shaders there), files to read and write. The setgid bit stays: without it what the app adds could not be deleted
    # over adb. Who "others" are is still limited by the app's own folder around it, which is not touched. On phones whose storage makes the owner up by the place
    # (sdcardfs, FUSE) chmod does nothing and nothing is needed: the listing shows the app's own user there
    Invoke-Adb @('shell', "find '$new' -type d -exec chmod g+s,o+rwx {} +") -Write -Try | Out-Null
    Invoke-Adb @('shell', "find '$new' -type f -exec chmod o+rw {} +") -Write -Try | Out-Null
    if ($DryRun) { return }
    $app = @(Get-Owners "stat -c '%u %A %n' '$files'")
    $all = $app + @(Get-Owners "find '$new' -exec stat -c '%u %A %n' {} +") + @($above | ForEach-Object { Get-Owners "stat -c '%u %A %n' '$_'" })
    if ($app.Count -ne 1 -or -not ($all | Where-Object { $_.Path -eq "$new/pack.tsv" })) {
        if ((Get-Device) -ne 1) { Stop-Prep 'adb failed: the phone went away' }
        Say '  note: this phone does not say who may read the copy, so that was not checked. If the app does not find the pack, use its Import pack.'
        return
    }
    $shut = @($all | Where-Object { ($_.Owner -ne $app[0].Owner -or $_.Owner -eq '2000') -and -not ($_.Read -and (-not $_.Dir -or $_.Enter)) })
    if ($shut.Count) { Invoke-Adb @('shell', "rm -rf '$new'") -Write -Try | Out-Null; Stop-Prep "the app cannot read what was copied: $($shut[0].Path) ($($shut.Count) of $($all.Count)). The phone did not take the change of permissions. Nothing was replaced. Copy $Out to the phone's Download folder yourself and use the app's Import pack." }
    Say "  checked: the app can read all $($all.Count) files and folders, its own folders among them"
}

# ---- -Push: where the app reads the packs from (AppStorage.packs: files/packs; the Switch 2 side's S2Dirs: files/s2/packs) ----
function Push-Pack {
    if (-not (Test-Path -LiteralPath "$Out\pack.tsv")) { Stop-Prep "$Out has no pack.tsv: nothing to copy." }
    $files = "/sdcard/Android/data/$AppId/files"
    $above = @(if ($side -eq 's2') { "$files/s2"; "$files/s2/packs" } else { "$files/packs" })
    $dest = $above[-1]
    $target = "$dest/$title"
    Say "== copy to the phone: $target"
    $n = Get-Device
    if ($n -ne 1) {
        if (-not $DryRun) { Stop-Prep 'Connect exactly one phone with USB debugging on (adb devices lists none or several).' }
        Say '  (dry run: no phone connected; the checks of the installed app are skipped)'
    } else {
        $inst = Invoke-Adb @('shell', 'pm', 'path', $AppId)
        if (-not ($inst | Where-Object { $_ -like 'package:*' })) { Stop-Prep $(if ("$inst" -match 'error:') { "adb failed: $inst" } else { "$AppId is not installed on the phone." }) }
        $ver = (Invoke-Adb @('shell', 'dumpsys', 'package', $AppId) | Where-Object { $_ -match 'versionName=' } | Select-Object -First 1) -replace '.*versionName=', ''
        $ver = "$ver".Trim()
        if (-not $ver) { Stop-Prep "adb failed: the version of $AppId could not be read" }
        if ($ver -ne $facts.version) {
            $msg = "The phone has $AppId $ver, the pack was made with the tools of $($facts.version): the phone would not take it as its own."
            if (-not $Force) { Stop-Prep "$msg Prepare again with -FromPhone (or -Force to copy anyway)." } else { Say "[RED] $msg (copied anyway: -Force)" }
        }
        $free = Invoke-Adb @('shell', 'df', '-k', '/sdcard') | Select-Object -Last 1
        Say "  phone storage: $free"
        # the app makes its own folder at its first start; made here instead, it would be the shell user's and shut to the app for good
        if (-not $DryRun -and -not (Test-Phone $files)) { Stop-Prep "the app has not been opened on the phone yet ($files is not there): open it once, then copy again." }
    }
    Say '  Close the game on the phone first (the app may hold the old pack open).'
    foreach ($d in $above) {   # made here, or by an earlier copy: the shell user's, so opened to the app as the pack is (that folder alone, never what is in it)
        if (-not (Test-Phone $d)) { Invoke-Adb @('shell', "mkdir -p '$d'") -Write | Out-Null }
        elseif (-not (Get-Owners "stat -c '%u %A %n' '$d'" | Where-Object { $_.Owner -eq '2000' -and -not $_.Enter })) { continue }
        Invoke-Adb @('shell', "chmod g+s,o+rwx '$d'") -Write -Try | Out-Null
    }
    Clear-Left "$target.partial"
    Invoke-Adb @('push', $Out, "$target.partial") -Write | Out-Null
    Open-ToApp "$target.partial" $above $files   # before the swap: a pack the app could not read never takes a working one's place
    # the app's own swap (PackZip.swapIn): the old pack aside as <id>.replaced, the new one in, the old one removed; PackZip.recover puts it back after a stop between
    $had = Test-Phone $target
    if ($had) { Clear-Left "$target.replaced" }
    Invoke-Adb @('shell', $(if ($had) { "mv '$target' '$target.replaced' && mv '$target.partial' '$target'" } else { "mv '$target.partial' '$target'" })) -Write -Try | Tee-Object -Variable said | Out-Null
    if (-not $script:adbOk) {
        $why = 'the prepared game could not be given its name'
        if (-not (Test-Phone $target) -and (Test-Phone "$target.replaced")) { Invoke-Adb @('shell', "mv '$target.replaced' '$target'") -Write -Try | Out-Null; $why += '; the one from before was put back' }
        Stop-Prep "adb failed: $why ($target)`n$($said -join "`n")"
    }
    # the old pack, and what earlier copies could not delete. The new one is in place: nothing here may stop
    $rest = @()
    foreach ($p in @("$target.replaced") + @(1..9 | ForEach-Object { "$target.$_.replaced" })) {
        if ($DryRun) { if ($p -eq "$target.replaced") { Invoke-Adb @('shell', "rm -rf '$p'") -Write | Out-Null }; continue }
        $r = "$(Invoke-Adb @('shell', "if [ -e '$p' ]; then echo there; else echo none; fi"))"
        if ($r -notmatch 'there') { continue }
        Invoke-Adb @('shell', "rm -rf '$p'") -Write -Try | Out-Null
        if (-not $script:adbOk) { $rest += $p }
    }
    if ($rest.Count) { Say "== left: a part of the old pack could not be deleted over adb ($($rest -join ', ')). It does no harm; the app removes it in Settings > Library > Storage." }
    if ($DryRun) { Say '== dry run: nothing was copied' } else { Say "== copied: open 3decker-NX; the game's card uses the pack (no Prepare needed)." }
}
