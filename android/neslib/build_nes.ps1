# 3DECKER-NX: makes android/neslib's two AARs (README.md, "Making the AARs") from source: nes-nestopia.aar (the Nestopia libretro core) and snes-supafaust.aar (the
# Supafaust libretro core and the app's bridge to the Super Nintendo's on-screen buttons). Nothing prebuilt is downloaded: each project is fetched from its
# official repository at the commit README.md pins (checked after the fetch) and built with the NDK (ndk-build, jni/Android.mk) and the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358, Git on the path. The game screen is the Game Boy's: an APK also needs
# android/gbalib's AARs (build_gba.ps1).
#   -Src    a folder for the checkouts and the build, outside the repository (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs   how many files are compiled at a time
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-nes-src'),
    [int]$Jobs = [Environment]::ProcessorCount
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
if (-not (Test-Path $ndk)) { throw "missing $ndk (SDK Manager: NDK 28.2.13676358)" }

# The pinned upstream commits (README.md's table says the same)
$pins = @(
    @{ Dir = 'nestopia'; Url = 'https://github.com/libretro/nestopia.git'; Commit = 'd071ee07c39b5501bb7de5122beae05e11649fc6' },
    @{ Dir = 'supafaust'; Url = 'https://github.com/libretro/supafaust.git'; Commit = '642d1d1b6684aa7e306a02a89885f3f5456a5157' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' }
)
New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path $d)) {
        # a commit is fetched by itself; LF checkouts: the patch is made against LF files
        git init -q $d
        if ($LASTEXITCODE -ne 0) { throw "git init $d failed" }
        git -C $d config core.autocrlf false
        git -C $d fetch -q --depth 1 $p.Url $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}

# A file Supafaust cannot load ends in "false" for LibretroDroid (its own error, shown by the game screen), not in a C++ exception that ends the process
# (patches/supafaust-load-error.patch). A checkout with an older copy of the patch is put back first; .tdx-patch records which
$sf = Join-Path $Src 'supafaust'
$patch = Join-Path $here 'patches\supafaust-load-error.patch'
$stamp = Join-Path $sf '.tdx-patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $sf checkout -q -- .
    git -C $sf apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the Supafaust patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The two cores: ndk-build with jni/Android.mk, arm64-v8a, 16 KB pages
$out = Join-Path $Src 'nes-build'
$fwd = { param($x) $x -replace '\\', '/' }
& (Join-Path $ndk 'ndk-build.cmd') "NDK_PROJECT_PATH=$(& $fwd $out)" "APP_BUILD_SCRIPT=$(& $fwd (Join-Path $here 'jni\Android.mk'))" `
    "NDK_APPLICATION_MK=$(& $fwd (Join-Path $here 'jni\Application.mk'))" "NES_SRC=$(& $fwd $Src)" "NESTOPIA_REV=$($pins[0].Commit.Substring(0, 10))" `
    "SUPAFAUST_REV=$($pins[1].Commit.Substring(0, 10))" "-j$Jobs"
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
foreach ($m in @('nes', 'libnestopia_libretro_android.so'), @('snes', 'libsupafaust_libretro_android.so')) {
    $jni = Join-Path $here "project\$($m[0])\jniLibs\arm64-v8a"
    New-Item -ItemType Directory -Force $jni | Out-Null
    Copy-Item (Join-Path $out "libs\arm64-v8a\$($m[1])") $jni -Force
}

# 2. The two libraries, against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\neslib\project clean :nes:assembleRelease :snes:assembleRelease `"-PnesSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\nes\build\outputs\aar\nes-release.aar') (Join-Path $here 'nes-nestopia.aar') -Force
Copy-Item (Join-Path $here 'project\snes\build\outputs\aar\snes-release.aar') (Join-Path $here 'snes-supafaust.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
