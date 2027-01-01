# 3DECKER-NX: makes android/saturnlib's AAR (README.md, "Making the AAR") from source: saturn-yabasanshiro.aar (the YabaSanshiro libretro core alone; its on-screen buttons are
# the PlayStation's, android/ps1lib). Nothing prebuilt is downloaded: the project is fetched from its repository at the commit pinned here and built with the NDK
# (ndk-build, jni/Android.mk) and the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358, Git on the path. The game screen is the Game Boy's (android/gbalib).
#   -Src       a folder for the checkout and the build, outside the repository
#   -Jobs      how many files are compiled at a time
#   -CoreOnly  stops after the core (the .so), before Gradle
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-saturn-src'),
    [int]$Jobs = 3,
    [switch]$CoreOnly
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
if (-not (Test-Path $ndk)) { throw "missing $ndk (SDK Manager: NDK 28.2.13676358)" }

# The pinned commit (README.md's table says the same), on the branch "yabasanshiro"
$url = 'https://github.com/libretro/yabause.git'
$commit = '848ad362e946dee15ff6f9fa66a61366913eda8e'
New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
$core = Join-Path $Src 'yabause'
if (-not (Test-Path (Join-Path $core '.git'))) {
    # a commit is fetched by itself; LF checkout: the patch is made against LF files
    git init -q $core
    git -C $core config core.autocrlf false
    git -C $core fetch -q --depth 1 $url $commit
    if ($LASTEXITCODE -ne 0) { throw "fetch of $commit from $url failed" }
    git -C $core -c advice.detachedHead=false checkout -q FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw "checkout of $commit failed" }
}
$head = (git -C $core rev-parse HEAD).Trim()
if ($head -ne $commit) { throw "$core is at $head, not the pinned $commit" }

# patches/saturn-3decker.patch (README.md says what it does). A checkout with an older copy of it is put back first; .tdx-patch records which
$patch = Join-Path $here 'patches\saturn-3decker.patch'
$stamp = Join-Path $core '.tdx-patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $core checkout -q -- .
    git -C $core apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The core: ndk-build with jni/Android.mk, arm64-v8a, 16 KB pages, only the libretro entry points visible (its own link.T)
$out = Join-Path $Src 'saturn-build'
New-Item -ItemType Directory -Force $out | Out-Null
$fwd = { param($x) $x -replace '\\', '/' }
& (Join-Path $ndk 'ndk-build.cmd') "NDK_PROJECT_PATH=$(& $fwd $out)" "APP_BUILD_SCRIPT=$(& $fwd (Join-Path $here 'jni\Android.mk'))" `
    "NDK_APPLICATION_MK=$(& $fwd (Join-Path $here 'jni\Application.mk'))" "SATURN_SRC=$(& $fwd $core)" "-j$Jobs"
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$jni = Join-Path $here 'project\saturn\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
Copy-Item (Join-Path $out 'libs\arm64-v8a\libyabasanshiro_libretro_android.so') $jni -Force
if ($CoreOnly) { Get-ChildItem $jni | Select-Object Name, Length; return }

# 2. The AAR
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\saturnlib\project clean :saturn:assembleRelease --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\saturn\build\outputs\aar\saturn-release.aar') (Join-Path $here 'saturn-yabasanshiro.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
