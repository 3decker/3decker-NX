#!/usr/bin/env python3
# 3DECKER-NX: Asterwake's Switch 2 launcher (s2/android/app, GPL-3.0, github.com/Link-248/asterwake) as the library module :s2 inside 3decker-NX's APK.
# Asterwake's own Gradle build (s2/android/app) makes its native side and assets (its APK); this script takes them and its sources into <out>:
#   java/     Asterwake's Java (src/main/java and src/ondevice/java) in the package dev.nxnative.android.s2: its resources, assets, processes, folders, preferences
#             and the libraries that 3decker-NX also has under the same names renamed (the s2_ / _s2 / s2/ forms below), and its BuildConfig as the module's
#   res/      its resources, every name prefixed s2_ (3decker-NX's own of the same names would otherwise replace them)
#   AndroidManifest.xml   its components (main and ondevice), without the launcher's entry points, with their processes renamed :<name>_s2
#   assets/s2/   its APK's assets
#   jniLibs/arm64-v8a/   its APK's libraries; the stage's ones 3decker-NX also has renamed *_s2.so (libpython3.14.so is the same file in both and is left out)
# Usage: import_s2.py <s2 tree> <Asterwake APK> <its BuildConfig.java> <libnxpack_s2.so> <out>
import re, shutil, sys, zipfile
from pathlib import Path

PKG, S2 = 'dev.nxnative.android', 'dev.nxnative.android.s2'
PREFIX = 's2_'
# the stage's libraries that 3decker-NX's APK has under the same name with other contents: renamed, and their loaders told (PackService's env, the Java literals)
STAGE_RENAME = ['libdmsh_xlate.so', 'libSPIRV-Tools-shared.so', 'libcra.so', 'libzbicdec.so']
# built by Asterwake's CMake with _s2 names already (s2/android/app/src/main/cpp/CMakeLists.txt)
BUILT_S2 = ['libnxadreno_s2.so', 'libhook_impl_s2.so', 'libmain_hook_s2.so', 'libunoodle_s2.so']
SHARED_SAME = ['libpython3.14.so']   # byte for byte the same in both APKs: 3decker-NX's copy serves both
PROCESSES = ['game', 'pack', 'selftest', 'readiness', 'oodle', 'nx_convert', 'gpu_prepare']
ASSET_DIRS = ['advanced', 'digest', 'fonts', 'licenses', 'companions', 'npu', 'pack', 'drivers']
RES_FILE_TYPES = {'drawable', 'mipmap', 'font', 'xml', 'layout', 'anim', 'animator', 'color', 'menu', 'raw', 'navigation', 'interpolator'}
VALUE_TAGS = r'string-array|integer-array|declare-styleable|string|color|dimen|style|bool|integer|attr|plurals|array|item|drawable|fraction'


def fail(m): print('[RED] import_s2: ' + m, file=sys.stderr); sys.exit(1)


def res_names(res):
    """{type: set(names)} of every resource the tree defines (files and values)"""
    out = {}
    for d in sorted(res.iterdir()):
        if not d.is_dir(): continue
        typ = d.name.split('-')[0]
        if typ == 'values':
            for f in d.glob('*.xml'):
                t = f.read_text(encoding='utf-8')
                for m in re.finditer(r'<(%s)\b[^>]*\bname="([^"]+)"' % VALUE_TAGS, t):
                    tag, name = m.group(1), m.group(2)
                    if tag == 'item':
                        tm = re.search(r'type="([^"]+)"', m.group(0))
                        if not tm: continue   # a style's item, not a resource
                        tag = tm.group(1)
                    typ2 = {'string-array': 'array', 'integer-array': 'array', 'declare-styleable': 'styleable'}.get(tag, tag)
                    out.setdefault(typ2, set()).add(name)
        elif typ in RES_FILE_TYPES:
            for f in d.iterdir():
                out.setdefault(typ, set()).add(f.name.split('.')[0])
    return out


def java_field(name): return name.replace('.', '_')


def xml_refs(t, names):
    """@type/name, @+type/name, ?attr/name, ?name and parent="Style" that name Asterwake's own resources take the prefix"""
    def ref(m):
        at, plus, typ, name = m.group(1), m.group(2) or '', m.group(3), m.group(4)
        return f'{at}{plus}{typ}/{PREFIX}{name}' if name in names.get(typ, ()) else m.group(0)
    t = re.sub(r'([@?])(\+)?(\w+)/([\w.]+)', ref, t)
    t = re.sub(r'\?(?!android:)([A-Za-z_]\w*)\b(?!/)', lambda m: '?' + PREFIX + m.group(1) if m.group(1) in names.get('attr', ()) else m.group(0), t)
    t = re.sub(r'(\bparent=")([\w.]+)(")', lambda m: m.group(1) + PREFIX + m.group(2) + m.group(3) if m.group(2) in names.get('style', ()) else m.group(0), t)
    return t


def convert_res(src_dirs, out, names):
    for src in src_dirs:
        for d in sorted(src.iterdir()):
            if not d.is_dir(): continue
            typ = d.name.split('-')[0]
            od = out / d.name; od.mkdir(parents=True, exist_ok=True)
            for f in d.iterdir():
                if typ == 'values':
                    t = f.read_text(encoding='utf-8')
                    t = re.sub(r'(<(?:%s)\b[^>]*\bname=")([^"]+)(")' % VALUE_TAGS,
                               lambda m: m.group(1) + PREFIX + m.group(2) + m.group(3) if not m.group(0).startswith('<item') or 'type="' in m.group(0) else m.group(0), t)
                    t = xml_refs(t, names)
                    (od / f.name).write_text(t, encoding='utf-8')
                else:
                    target = od / (PREFIX + f.name)
                    if f.suffix == '.xml':
                        target.write_text(xml_refs(f.read_text(encoding='utf-8'), names), encoding='utf-8')
                    else:
                        shutil.copyfile(f, target)


def convert_java(t, names, fname):
    t = re.sub(r'^package dev\.nxnative\.android;', 'package dev.nxnative.android.s2;', t, flags=re.M)
    t = t.replace('import dev.nxnative.android.', 'import dev.nxnative.android.s2.')
    t = re.sub(r'(?<![\w.])dev\.nxnative\.android\.(?!s2\b)([A-Z])', r'dev.nxnative.android.s2.\1', t)
    # resources: R.<type>.<name> of Asterwake's own (android.R's untouched)
    def rref(m):
        pre, typ, field = m.group(1), m.group(2), m.group(3)
        if pre.endswith('android.'): return m.group(0)
        fields = {java_field(n) for n in names.get(typ, ())}
        if typ == 'styleable':   # R.styleable.Name and R.styleable.Name_attr
            base = field.split('_')[0]
            return f'{pre}R.{typ}.{PREFIX}{field}' if base in fields or field in fields else m.group(0)
        return f'{pre}R.{typ}.{PREFIX}{field}' if field in fields else m.group(0)
    t = re.sub(r'((?:\b[\w.]*\.)?)\bR\.(\w+)\.(\w+)', rref, t)
    # assets: under assets/s2/, every read of one (a literal or a variable: AdvancedTable.ASSET, ThorProfile's, Fsr4Payload's) takes the folder
    t = re.sub(r'getAssets\(\)\.(open|list)\(', r'getAssets().\1("s2/" + ', t)
    # processes and the logs provider's authority
    for p in PROCESSES: t = t.replace(f'":{p}"', f'":{p}_s2"')
    t = t.replace('".logs"', '".s2logs"')
    # the packer's intent actions: their own, beside 3decker-NX's packer of the same names
    t = t.replace('"dev.nxnative.android.pack.', '"dev.nxnative.android.s2.pack.')
    # preferences: files of their own
    t = prefs_calls(t)
    # the app's folders: s2/ inside each (packs, saves, temp, logs, the packer's unpack, keys)
    for meth in ('getExternalFilesDir(null)', 'getFilesDir()', 'getNoBackupFilesDir()', 'getCacheDir()', 'getExternalCacheDir()'):
        name = meth.split('(')[0]
        t = re.sub(r'(\b[\w.]+(?:\([^()]*\))?)\.' + re.escape(meth), lambda m: f'S2Dirs.{name}({m.group(1)})', t)
        t = re.sub(r'(?<![\w.])' + re.escape(meth), f'S2Dirs.{name}(this)', t)
    # the libraries 3decker-NX also has
    t = t.replace('System.loadLibrary("nxpack")', 'System.loadLibrary("nxpack_s2")')
    t = t.replace('System.loadLibrary("unoodle")', 'System.loadLibrary("unoodle_s2")')
    for lib in STAGE_RENAME + ['libunoodle.so']:
        t = t.replace(f'"{lib}"', '"' + lib[:-3] + '_s2.so"')
    if fname == 'PackService.java':
        anchor = 'PackEngine.setenv("DM_OODLE_OOZ_LIB", "libunoodle_s2.so");'
        if anchor not in t: fail('PackService.java: no DM_OODLE_OOZ_LIB line')
        t = t.replace(anchor, anchor + '\n        // 3DECKER-NX: the stage libraries renamed beside 3decker-NX\'s own (import_s2.py)\n'
                      '        PackEngine.setenv("DM_CRA_LIB", "libcra_s2.so");\n        PackEngine.setenv("DM_ZBIC_LIB", "libzbicdec_s2.so");')
    if fname == 'GpuDriver.java':   # one GPU driver store for the whole app (the app's ConsoleDrivers): the app's files/gpu_drivers/, not an s2/ one of its own
        old = 'static File root(Context c) { return new File(S2Dirs.getFilesDir(c), "gpu_drivers"); }'
        if old not in t: fail('GpuDriver.java: no root(Context) line')
        t = t.replace(old, 'static File root(Context c) { return S2Dirs.gpuDrivers(c); }', 1)
    if fname == 'ThorProfile.java':   # the shared store: a retired bundled build stays while any console picks it (3decker-NX's own picks too, S2DriverKeep)
        old = 'java.util.Set<Object> keep = new java.util.HashSet<>(Prefs.of(c).getAll().values());'
        if old not in t: fail('ThorProfile.java: no dropRetired keep line')
        t = t.replace(old, old + '\n        keep.addAll(S2DriverKeep.picks(Prefs.of(c).getAll(), S2Dirs.prefs(c, "launcher").getAll()));', 1)
    if fname == 'DriverZip.java':   # in the shared store its unfinished installs have names of their own: neither side's clean-up (recover) takes the other's
        old = 'static final String INSTALLING = ".installing", REPLACED = ".replaced-";'
        if old not in t: fail('DriverZip.java: no INSTALLING / REPLACED line')
        t = t.replace(old, 'static final String INSTALLING = ".s2installing", REPLACED = ".s2replaced-";', 1)
    if fname == 'Prefs.java':   # the build label a game and Home show: 3decker-NX's version, not Asterwake's own (0.1, its commit, "unofficial build")
        anchor = '    static String buildTag(Context ctx) {'
        if anchor not in t: fail('Prefs.java: no buildTag(Context)')
        t = t.replace(anchor, '    /** 3DECKER-NX: "3decker-NX 1.3.1 · Switch 2" (import_s2.py): the label in a game and on Home. Logs keep Asterwake\'s own tag too (buildTagAsterwake) */\n'
                      '    static String buildTag(Context ctx) {\n'
                      '        String v = "";\n'
                      '        try { v = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0).versionName; } catch (Exception e) { }\n'
                      '        if (v == null) v = "";\n'
                      '        int dash = v.indexOf(\'-\');\n'
                      '        return "3decker-NX " + (dash > 0 ? v.substring(0, dash) : v) + " \\u00b7 Switch 2";\n'
                      '    }\n\n'
                      '    static String buildTagAsterwake(Context ctx) {', 1)
    if fname == 'GameActivity.java':   # the log's first line: 3decker-NX's label, then Asterwake's tag (its commit), as before
        old = '"NX_BUILD_TAG=" + Prefs.buildTag(this) + '
        if old not in t: fail('GameActivity.java: no NX_BUILD_TAG line')
        t = t.replace(old, '"NX_BUILD_TAG=" + Prefs.buildTag(this) + " \\u00b7 " + Prefs.buildTagAsterwake(this) + ', 1)
    return t


def prefs_calls(t):
    """Each getSharedPreferences(name, mode) as S2Dirs.prefs(context, "s2_" + name): the app's one way to open a settings file (its SafePrefs: several processes write it)"""
    call = re.compile(r'((?:[A-Za-z_]\w*(?:\(\))?\.)*)getSharedPreferences\(\s*([^,()]+?)\s*,\s*(?:[\w.]+(?:\s*\|\s*[\w.]+)*)\s*\)')
    out = []
    for line in t.split('\n'):
        if not line.lstrip().startswith(('*', '//', '/*')):
            line = call.sub(lambda m: f'S2Dirs.prefs({m.group(1)[:-1] or "this"}, "s2_" + {m.group(2)})', line)
            if 'getSharedPreferences(' in line.split('//')[0]: fail(f'a getSharedPreferences call not understood: {line.strip()}')
        out.append(line)
    return '\n'.join(out)


NXAPP = '''package dev.nxnative.android.s2;

import android.app.Application;

/** 3DECKER-NX: Asterwake's Application setup (its NxApp), run from 3decker-NX's Application in every process (dev.nxnative.android.NxApp) */
public final class NxApp {
    static Application app;
    private NxApp() {}

    public static void init(Application a) {
        app = a;
        LayerPending.alive = pid -> {
            try { android.system.Os.kill(pid, 0); return true; }
            catch (android.system.ErrnoException e) { return e.errno != android.system.OsConstants.ESRCH; }
        };
        Words.source = new Words.Source() {   // its resources carry the s2_ prefix (import_s2.py)
            @Override public String string(String key) {
                int id = a.getResources().getIdentifier("s2_" + key, "string", a.getPackageName());
                return id == 0 ? null : a.getResources().getString(id);
            }
            @Override public String plural(String key, int count) {
                int id = a.getResources().getIdentifier("s2_" + key, "plurals", a.getPackageName());
                return id == 0 ? null : a.getResources().getQuantityText(id, count).toString();
            }
        };
        Profile.registry = new java.io.File(S2Dirs.getNoBackupFilesDir(a), "generated-profiles");
        PickedNup.install(a);
        ShaderLibs.appFiles = S2Dirs.getExternalFilesDir(a);
        Readiness.minSdk = BuildConfig.NX_MIN_SDK;
        UpdateCheck.android12 = BuildConfig.NX_MIN_SDK < 33;
    }

    /** Asterwake's own day / night choice is not applied: 3decker-NX's theme decides for the whole app */
    static void applyTheme(android.content.Context c) {}
}
'''

S2DRIVERKEEP = '''package dev.nxnative.android.s2;

import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** 3DECKER-NX: the driver folders any console picks, from the settings files given (its own s2_launcher, 3decker-NX's launcher: Switch 1's app-wide and per-game
 *  picks and ConsoleDrivers' GameCube / Wii, Wii U and 3DS picks): every text value, as ThorProfile.dropRetired already keeps its own. No Android classes
 *  (dm/tools/tests/test_android_s2_driver_keep.py runs it on the JVM) */
public final class S2DriverKeep {
    private S2DriverKeep() {}

    @SafeVarargs
    public static Set<Object> picks(Map<String, ?>... files) {
        Set<Object> out = new HashSet<>();
        for (Map<String, ?> f : files) {
            if (f == null) continue;
            for (Object v : f.values()) if (v instanceof String && !((String) v).isEmpty()) out.add(v);
        }
        return out;
    }
}
'''

S2DIRS = '''package dev.nxnative.android.s2;

import android.content.Context;
import java.io.File;

/** 3DECKER-NX: the Switch 2 side's folders, each an s2/ folder inside the app's own, so its packs, saves, temp, logs, keys and packer never meet 3decker-NX's */
public final class S2Dirs {
    private S2Dirs() {}
    private static File in(File f) { if (f == null) return null; File d = new File(f, "s2"); d.mkdirs(); return d; }
    public static File getExternalFilesDir(Context c) { return in(c.getExternalFilesDir(null)); }
    public static File getFilesDir(Context c) { return in(c.getFilesDir()); }
    public static File getNoBackupFilesDir(Context c) { return in(c.getNoBackupFilesDir()); }
    public static File getCacheDir(Context c) { return in(c.getCacheDir()); }
    public static File getExternalCacheDir(Context c) { return in(c.getExternalCacheDir()); }
    /** The app's one GPU driver store, beside 3decker-NX's own drivers (its ConsoleDrivers moves an older files/s2/gpu_drivers/ in once, when this is true) */
    public static final boolean SHARED_GPU_DRIVERS = true;
    public static File gpuDrivers(Context c) { return new File(c.getFilesDir(), "gpu_drivers"); }
    /** How the app opens a settings file (its SafePrefs), set by its S2.files() before anything of this side runs */
    public static volatile java.util.function.BiFunction<Context, String, android.content.SharedPreferences> prefs;
    @SuppressWarnings("deprecation")
    public static android.content.SharedPreferences prefs(Context c, String name) {
        java.util.function.BiFunction<Context, String, android.content.SharedPreferences> p = prefs;
        return p != null ? p.apply(c, name) : c.getSharedPreferences(name, Context.MODE_MULTI_PROCESS);
    }
}
'''


def manifest(main, ondevice, names):
    def body(p):
        t = p.read_text(encoding='utf-8')
        return t
    m = body(main); o = body(ondevice)
    perms = re.findall(r'\s*<uses-permission\b[^>]*/>', m) + re.findall(r'\s*<uses-permission\b[^>]*/>', o)
    feats = re.findall(r'\s*<uses-feature\b[^>]*/>', m)
    queries = re.findall(r'\s*<queries>.*?</queries>', m, flags=re.S)
    app_m = re.search(r'<application\b[^>]*>(.*)</application>', m, flags=re.S).group(1)
    app_o = re.search(r'<application\b[^>]*>(.*)</application>', o, flags=re.S).group(1)
    comps = app_m + app_o
    comps = re.sub(r'<!--.*?-->', '', comps, flags=re.S)
    comps = re.sub(r'\s*<activity-alias\b.*?</activity-alias>', '', comps, flags=re.S)
    comps = re.sub(r'\s*<activity-alias\b[^>]*/>', '', comps, flags=re.S)
    comps = re.sub(r'\s*<intent-filter>.*?</intent-filter>', '', comps, flags=re.S)   # its launcher and HOME entries: 3decker-NX opens it
    for p in PROCESSES: comps = comps.replace(f'android:process=":{p}"', f'android:process=":{p}_s2"')
    comps = comps.replace('${applicationId}.logs', '${applicationId}.s2logs')
    comps = comps.replace('android:taskAffinity="${applicationId}.game"', 'android:taskAffinity="${applicationId}.s2game"')
    comps = comps.replace('android:taskAffinity="${applicationId}.lower"', 'android:taskAffinity="${applicationId}.s2lower"')
    comps = re.sub(r'android:name="\.', 'android:name="dev.nxnative.android.s2.', comps)
    comps = comps.replace('android:exported="true"', 'android:exported="false"')
    comps = xml_refs(comps, names)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!-- generated by android/s2lib/import_s2.py from Asterwake\'s manifests -->\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android">' + ''.join(perms) + ''.join(feats) + ''.join(queries) +
            '\n    <application>' + comps + '\n    </application>\n</manifest>\n')


def main():
    if len(sys.argv) != 6: fail('usage: import_s2.py <s2 tree> <Asterwake APK> <BuildConfig.java> <libnxpack_s2.so> <out>')
    tree, apk, bc, nxpack, out = (Path(a) for a in sys.argv[1:])
    app = tree / 'android/app/src'
    if out.exists(): shutil.rmtree(out)
    res_srcs = [app / 'main/res', app / 'variant-play/res']
    names = {}
    for r in res_srcs:
        for k, v in res_names(r).items(): names.setdefault(k, set()).update(v)
    names.setdefault('string', set()).add('app_name')   # Asterwake's Gradle resValue: here a string of the module's own
    convert_res(res_srcs, out / 'res', names)
    (out / 'res/values/s2_app.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <string name="s2_app_name">3decker-NX Switch 2</string>\n</resources>\n', encoding='utf-8')
    jout = out / 'java/dev/nxnative/android/s2'; jout.mkdir(parents=True)
    n = 0
    for src in (app / 'main/java/dev/nxnative/android', app / 'ondevice/java/dev/nxnative/android'):
        for f in sorted(src.rglob('*.java')):
            rel = f.relative_to(src)
            if rel.as_posix() == 'NxApp.java': continue
            dst = jout / rel; dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(convert_java(f.read_text(encoding='utf-8'), names, f.name), encoding='utf-8'); n += 1
    (jout / 'NxApp.java').write_text(NXAPP, encoding='utf-8')
    (jout / 'S2Dirs.java').write_text(S2DIRS, encoding='utf-8')
    (jout / 'S2DriverKeep.java').write_text(S2DRIVERKEEP, encoding='utf-8')
    b = bc.read_text(encoding='utf-8')
    b = re.sub(r'^package dev\.nxnative\.android;', 'package dev.nxnative.android.s2;', b, flags=re.M)
    # the package is 3decker-NX's, whichever build: read from this process's name ("<package>" or "<package>:<process>"), never Asterwake's own
    b, k = re.subn(r'APPLICATION_ID = "[^"]*";', 'APPLICATION_ID = android.app.Application.getProcessName().split(":")[0];', b)
    if k != 1: fail('BuildConfig.java: no APPLICATION_ID')
    b = b.replace('public final class BuildConfig', '/** 3DECKER-NX: Asterwake\'s generated BuildConfig, taken by import_s2.py */\npublic final class BuildConfig')
    (jout / 'BuildConfig.java').write_text(b, encoding='utf-8')
    (out / 'AndroidManifest.xml').write_text(manifest(app / 'main/AndroidManifest.xml', app / 'ondevice/AndroidManifest.xml', names), encoding='utf-8')
    libs = out / 'jniLibs/arm64-v8a'; libs.mkdir(parents=True)
    assets = out / 'assets/s2'; assets.mkdir(parents=True)
    with zipfile.ZipFile(apk) as z:
        for e in z.infolist():
            if e.is_dir(): continue
            if e.filename.startswith('lib/arm64-v8a/'):
                name = e.filename.rsplit('/', 1)[1]
                if name in SHARED_SAME or name == 'libnxpack.so': continue
                if name in STAGE_RENAME: name = name[:-3] + '_s2.so'
                elif name in ('libnxadreno.so', 'libhook_impl.so', 'libmain_hook.so', 'libunoodle.so'): fail(f'{name} was not built with its _s2 name')
                (libs / name).write_bytes(z.read(e))
            elif e.filename.startswith('assets/'):
                p = assets / e.filename[len('assets/'):]; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(z.read(e))
    for want in BUILT_S2:
        if not (libs / want).is_file(): fail(f'the Asterwake APK has no {want}')
    shutil.copyfile(nxpack, libs / 'libnxpack_s2.so')
    if not (assets / 'thor/turnip.zip').is_file():   # build_s2.ps1 -NoThor, or Asterwake's build run by hand without -PnxThorDriver
        print('[WARN] import_s2: the Asterwake APK bundles no Turnip (assets/thor/turnip.zip): Switch 2 games start on the phone\'s own driver', file=sys.stderr)
    print(f'import_s2: {n} Java files, {sum(len(v) for v in names.values())} resources, {len(list(libs.iterdir()))} libraries, '
          f'{sum(1 for _ in assets.rglob("*") if _.is_file())} assets -> {out}')


if __name__ == '__main__':
    main()
