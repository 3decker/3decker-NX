# The phone's side of prep.ps1 (-Push, -PushOnly), over adb. Dot-sourced by it: it uses its Say, Stop-Prep, $adb, $DryRun, $Force, $AppId, $facts, $side, $title and $Out.
# peanuts/tests/test_pc_app.py runs this file against a made-up phone. Every shell command is kept simple (one tool, single quotes) for the oldest phones' shells.

function Invoke-Adb([string[]]$a, [switch]$Write) {
    # adb itself (push). -Write: a command that changes the phone: shown, only shown with -DryRun, and this script stops when it fails
    $shown = 'adb ' + (($a | ForEach-Object { if ($_ -match '[\s;&|]') { '"' + $_ + '"' } else { $_ } }) -join ' ')
    if ($Write -and $DryRun) { Say "  (dry run) $shown"; return @() }
    if ($Write) { Say "  $shown" }
    $r = & $adb @a 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0 -and $Write) { Stop-Prep "adb failed: $shown`n$($r -join "`n")" }
    return $r
}

function Invoke-Phone([string]$command, [switch]$Write, [switch]$Try, [switch]$After) {
    # One shell command on the phone. The phone says at the end that it got there and how it went ("nx-end 0"): an answer without that line was cut, and is never taken
    # for an empty one. A cut stops this script, unless -After (the new pack is in place, or may be: the caller asks again); $script:gone says so. A command that fails
    # stops it with -Write, unless -Try; $script:adbOk says how it went
    $script:adbOk = $true; $script:gone = $false
    if ($Write -and $DryRun) { Say "  (dry run) adb shell `"$command`""; return @() }
    if ($Write) { Say "  adb shell `"$command`"" }
    $all = @(& $adb shell "$command; echo nx-end `$?" 2>&1 | ForEach-Object { "$_" })
    $end = @($all | Where-Object { $_ -match '^nx-end \d+\s*$' })
    $r = @($all | Where-Object { $_ -notmatch '^nx-end \d+\s*$' })
    if (-not $end.Count) {
        $script:adbOk = $false; $script:gone = $true
        if (-not $After) { Stop-Prep "adb failed: adb shell `"$command`"`nthe phone stopped answering`n$($r -join "`n")" }
    } elseif ($end[-1].Trim() -ne 'nx-end 0') {
        $script:adbOk = $false
        if ($Write -and -not $Try) { Stop-Prep "adb failed: adb shell `"$command`"`n$($r -join "`n")" }
        if ($Write -and $r.Count) { Say "  $($r -join "`n  ")" }
    }
    return $r
}

function Get-Device {
    # how many phones are ready; with ANDROID_SERIAL (which adb follows by itself) only that one counts
    if (-not (Test-Path $adb)) { return $null }
    $lines = & $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -match '\tdevice$' -and (-not $env:ANDROID_SERIAL -or $_.StartsWith("$env:ANDROID_SERIAL`t")) }
    return @($lines).Count
}

function Test-Phone([string]$path, [switch]$After) {
    # whether path is on the phone; with -After: $null when the phone did not answer
    if ($DryRun) { return $false }
    $r = @(Invoke-Phone "if [ -e '$path' ]; then echo there; else echo none; fi" -After:$After)
    if ($script:gone) { return $null }
    return [bool]($r -match '^there\s*$')
}

function Clear-Left([string]$path) {
    # Frees <packs>/<title ID>.partial or .replaced, names only this swap and the app's own (PackZip) use. What the app wrote inside may not be ours to delete: such a
    # rest is given another name, <title ID>.<1-9>.replaced, so that it is in nobody's way; it is tried again at the next copy, and the app's Storage lists it
    if (-not (Test-Phone $path)) { return }
    Invoke-Phone "rm -rf '$path'" -Write -Try | Out-Null
    if (-not (Test-Phone $path)) { return }
    foreach ($n in 1..9) {
        if (Test-Phone "$target.$n.replaced") { continue }
        Invoke-Phone "mv '$path' '$target.$n.replaced'" -Write -Try | Out-Null
        if (-not (Test-Phone $path)) { return }
        break
    }
    Stop-Prep "$path is left from an earlier copy and could not be deleted or renamed."
}

function Get-Owners([string]$command) {
    # each path's owner, mode and name; empty when this phone's tools do not say
    Invoke-Phone $command | ForEach-Object { if ($_ -match '^(\d+) ([-dl])[-rwxsStT]{6}([-r])([-w])([-xtT]) (.+?)\s*$') {
        [pscustomobject]@{ Owner = $Matches[1]; Dir = $Matches[2] -eq 'd'; Read = $Matches[3] -eq 'r'; Enter = $Matches[5] -cin 'x', 't'; Path = $Matches[6] } } }
}

function Open-ToApp([string]$new, [string[]]$above, [string]$files) {
    # What adb writes belongs to the phone's shell user, and on many phones the app is then shut out of it ("has no pack.tsv"). So what was copied is opened to "others":
    # folders to enter and write (the app builds its shaders there), files to read and write. The setgid bit stays: without it what the app adds could not be deleted
    # over adb. Who "others" are is still limited by the app's own folder around it, which is not touched. On phones whose storage makes the owner up by the place
    # (sdcardfs, FUSE) chmod does nothing and nothing is needed: the listing shows the app's own user there
    Invoke-Phone "find '$new' -type d -exec chmod g+s,o+rwx {} +" -Write -Try | Out-Null
    Invoke-Phone "find '$new' -type f -exec chmod o+rw {} +" -Write -Try | Out-Null
    if ($DryRun) { return }
    $app = @(Get-Owners "stat -c '%u %A %n' '$files'")
    $all = $app + @(Get-Owners "find '$new' -exec stat -c '%u %A %n' {} +") + @($above | ForEach-Object { Get-Owners "stat -c '%u %A %n' '$_'" })
    if ($app.Count -ne 1 -or -not ($all | Where-Object { $_.Path -eq "$new/pack.tsv" })) {   # it did answer (Invoke-Phone), but not that
        Say '  note: this phone does not say who may read the copy, so that was not checked. If the app does not find the pack, use its Import pack.'
        return
    }
    $shut = @($all | Where-Object { ($_.Owner -ne $app[0].Owner -or $_.Owner -eq '2000') -and -not ($_.Read -and (-not $_.Dir -or $_.Enter)) })
    if ($shut.Count) { Invoke-Phone "rm -rf '$new'" -Write -Try | Out-Null; Stop-Prep "the app cannot read what was copied: $($shut[0].Path) ($($shut.Count) of $($all.Count)). The phone did not take the change of permissions. Nothing was replaced. Copy $Out to the phone's Download folder yourself and use the app's Import pack." }
    Say "  checked: the app can read all $($all.Count) files and folders, its own folders among them"
}

function Get-Missing([string]$dir, [switch]$After) {
    # the files of the pack on this PC that are not in dir on the phone, or have another size there (-After: only not there, as the app may have begun to use it)
    $there = New-Object 'Collections.Generic.Dictionary[string,long]'
    foreach ($l in @(Invoke-Phone "find '$dir' -type f -exec stat -c '%s %n' {} +" -After:$After)) { if ($l -match '^(\d+) (.+?)\s*$') { $there[$Matches[2]] = [long]$Matches[1] } }
    if (-not $there.Count -and -not $script:gone) { foreach ($l in @(Invoke-Phone "find '$dir' -type f" -After:$After)) { if ($l.StartsWith("$dir/")) { $there[$l.Trim()] = -1 } } }   # no stat: names only
    if ($script:gone) { return }
    $top = (Get-Item -LiteralPath $Out -Force).FullName.TrimEnd('\')
    foreach ($f in Get-ChildItem -LiteralPath $top -Recurse -File -Force) {
        $n = "$dir/" + $f.FullName.Substring($top.Length + 1).Replace('\', '/')
        if (-not $there.ContainsKey($n) -or (-not $After -and $there[$n] -ge 0 -and $there[$n] -ne $f.Length)) { $n }
    }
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
        if (-not (Invoke-Phone "pm path $AppId" | Where-Object { $_ -like 'package:*' })) { Stop-Prep "$AppId is not installed on the phone." }
        $ver = (Invoke-Phone "dumpsys package $AppId" | Where-Object { $_ -match 'versionName=' } | Select-Object -First 1) -replace '.*versionName=', ''
        $ver = "$ver".Trim()
        if (-not $ver) { Stop-Prep "adb failed: the version of $AppId could not be read" }
        if ($ver -ne $facts.version) {
            $msg = "The phone has $AppId $ver, the pack was made with the tools of $($facts.version): the phone would not take it as its own."
            if (-not $Force) { Stop-Prep "$msg Prepare again with -FromPhone (or -Force to copy anyway)." } else { Say "[RED] $msg (copied anyway: -Force)" }
        }
        $free = Invoke-Phone 'df -k /sdcard' | Select-Object -Last 1
        Say "  phone storage: $free"
        # the app makes its own folder at its first start; made here instead, it would be the shell user's and shut to the app for good
        if (-not $DryRun -and -not (Test-Phone $files)) {
            Invoke-Phone "ls '/sdcard/Android/data'" | Out-Null
            if (-not $script:adbOk) { Stop-Prep "this phone does not show the apps' folders to this program (/sdcard/Android/data). Nothing was replaced. Copy $Out to the phone's Download folder yourself and use the app's Import pack." }
            Stop-Prep "the app has not been opened on the phone yet ($files is not there): open it once, then copy again."
        }
    }
    Say '  Close the game on the phone first (the app may hold the old pack open).'
    foreach ($d in $above) {   # made here, or by an earlier copy: the shell user's, so opened to the app as the pack is (that folder alone, never what is in it)
        if (-not (Test-Phone $d)) { Invoke-Phone "mkdir -p '$d'" -Write | Out-Null }
        elseif (-not (Get-Owners "stat -c '%u %A %n' '$d'" | Where-Object { $_.Owner -eq '2000' -and -not $_.Enter })) { continue }
        Invoke-Phone "chmod g+s,o+rwx '$d'" -Write -Try | Out-Null
    }
    Clear-Left "$target.partial"
    Invoke-Adb @('push', $Out, "$target.partial") -Write | Out-Null
    Open-ToApp "$target.partial" $above $files   # before the swap: a pack the app could not read never takes a working one's place
    # the app's own swap (PackZip.swapIn): the old pack aside as <id>.replaced, the new one in, the old one removed; PackZip.recover puts it back after a stop between
    $had = Test-Phone $target
    if ($had) { Clear-Left "$target.replaced" }
    if (-not $DryRun) {   # last of all: something on the phone (the app's Storage, a cleaner) may have deleted a part of the copy meanwhile
        $miss = @(Get-Missing "$target.partial")
        if ($miss.Count) { Stop-Prep "a part of the copy went missing on the phone: $($miss[0]) ($($miss.Count) files). Nothing was replaced." }
    }
    $said = Invoke-Phone $(if ($had) { "mv '$target' '$target.replaced' && mv '$target.partial' '$target'" } else { "mv '$target.partial' '$target'" }) -Write -Try -After
    if (-not $script:adbOk) {
        # refused, or cut before, in or after it: only the phone knows
        $cut = $script:gone; $part = $null
        foreach ($i in 1..3) { $part = Test-Phone "$target.partial" -After; if ($part -ne $null) { break }; Start-Sleep 1 }
        $new = Test-Phone $target -After
        if ($part -eq $null -or $new -eq $null) { Stop-Prep "adb failed: the connection was lost while the new pack was put in place ($target): copy again to be sure." }
        if ($new -and -not $part) { Say '  the connection was cut, and the phone was asked again: the new pack is in place' }
        else {
            $why = 'the prepared game could not be given its name'
            if (-not $new -and (Test-Phone "$target.replaced")) {
                Invoke-Phone "mv '$target.replaced' '$target'" -Write -Try | Out-Null
                $why += $(if (Test-Phone $target) { '; the one from before was put back' } else { "; the one from before is still on the phone as $target.replaced, and the app puts it back when it starts" })
            }
            Stop-Prep "adb failed: $why ($target)`n$(if ($cut) { "the phone stopped answering`n" })$($said -join "`n")"
        }
    }
    # in place, but not whole after all: the old one comes back
    $miss = @(if (-not $DryRun) { Get-Missing $target -After })
    if ($miss.Count) {
        Invoke-Phone $(if ($had) { "mv '$target' '$target.partial' && mv '$target.replaced' '$target'" } else { "mv '$target' '$target.partial'" }) -Write -Try -After | Out-Null
        $back = $(if ($had -and $script:adbOk) { 'The one from before was put back.' } else { 'Copy again.' })
        Stop-Prep "a part of the copy went missing on the phone: $($miss[0]) ($($miss.Count) files). $back"
    }
    # the old pack, and what earlier copies could not delete. The new one is in place: nothing here may stop
    $rest = @()
    foreach ($p in @("$target.replaced") + @(1..9 | ForEach-Object { "$target.$_.replaced" })) {
        if ($DryRun) { if ($p -eq "$target.replaced") { Invoke-Phone "rm -rf '$p'" -Write | Out-Null }; continue }
        $is = Test-Phone $p -After
        if ($is) { Invoke-Phone "rm -rf '$p'" -Write -Try -After | Out-Null; if (-not $script:adbOk) { $rest += $p } }
        if ($script:gone) { if ($had -and -not $is) { $rest += $p }; break }
    }
    if ($rest.Count) { Say "== left: a part of the old pack could not be deleted over adb ($($rest -join ', ')). It does no harm; the app removes it in Settings > Library > Storage." }
    if ($DryRun) { Say '== dry run: nothing was copied' } else { Say "== copied: open 3decker-NX; the game's card uses the pack (no Prepare needed)." }
}
