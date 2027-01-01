"""Exercise the launch and pack-service profile cache across a same-version APK update, with the pairs and recorded programs made from tools.zip (ProfilePairs, ProfileManifest)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class GenericProfileInstall(unittest.TestCase):
    def test_install_update_and_modded_pack(self):
        sources = {
            'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
    public static class NameNotFoundException extends Exception {}
    public long lastUpdateTime = 1700000000123L;
    public PackageManager getPackageInfo(String pkg, int flags) throws NameNotFoundException { return this; }
}''',
            'android/content/Context.java': '''package android.content;
import android.content.pm.PackageManager;
import android.content.res.AssetFileDescriptor;
import java.io.*;
import java.nio.file.*;
public class Context {
    public int opens, fds;
    public byte[] profile = {1}, seed = {2}, programs = {7};
    public byte[] tools;   // pack/tools.zip
    public boolean stored = true;   // whether the APK stores it, so openFd can give its range
    public final PackageManager pm = new PackageManager();
    public PackageManager getPackageManager() { return pm; }
    public String getPackageName() { return "test"; }
    public File getFilesDir() { return new File("private"); }
    public Context getAssets() { return this; }
    public Context getApplicationContext() { return this; }
    public InputStream open(String path) throws IOException {
        opens++;
        if (path.equals("pack/tools.zip")) {
            if (tools == null) throw new FileNotFoundException(path);
            return new ByteArrayInputStream(tools);
        }
        if (path.startsWith("profiles/0100000000AAA000.")) throw new FileNotFoundException(path);   // a game the APK lacks
        byte[] bytes = path.endsWith(".seed") ? seed : path.endsWith(".programs") ? programs : profile;
        if (bytes == null) throw new FileNotFoundException(path);
        return new ByteArrayInputStream(bytes);
    }
    public AssetFileDescriptor openFd(String path) throws IOException {
        fds++;
        if (!path.equals("pack/tools.zip") || tools == null || !stored) throw new FileNotFoundException(path);
        File apk = new File("apk");
        byte[] before = new byte[1234];
        Files.write(apk.toPath(), before);
        Files.write(apk.toPath(), tools, StandardOpenOption.APPEND);
        return new AssetFileDescriptor(apk, before.length, tools.length);
    }
}''',
            'android/content/res/AssetFileDescriptor.java': '''package android.content.res;
import java.io.*;
public class AssetFileDescriptor implements Closeable {
    private final File file; private final long start, length;
    public AssetFileDescriptor(File file, long start, long length) { this.file = file; this.start = start; this.length = length; }
    public long getStartOffset() { return start; }
    public long getLength() { return length; }
    public FileInputStream createInputStream() throws IOException { return new FileInputStream(file); }
    public void close() {}
}''',
            'dev/peanuts/build/ModdedBuild.java': '''package dev.peanuts.build;
public class ModdedBuild { public static boolean isVariantPack(java.io.File pack) { return pack.getName().equals("variant"); } }''',
            'dev/peanuts/ui/Lang.java': '''package dev.peanuts.ui;
public class Lang { public static String format(String s, Object... a) { return String.format(s, a); } }''',
            'dev/nxnative/android/BuildConfig.java': '''package dev.nxnative.android;
public class BuildConfig { public static boolean NX_GENERIC_HOST = true; public static String NX_KITS = "bundled", VERSION_NAME = "0.1.10", NX_KITS_KEY = "", NX_PROFILES = "", NX_DMSH_VK_CHAIN = ""; public static boolean NX_MOD_KITS = true; }''',
            'Check.java': '''import android.content.Context;
import dev.peanuts.build.GenericProfile;
import dev.nxnative.android.BuildConfig;
import java.nio.file.*;
import java.util.Arrays;
import java.util.List;

public class Check {
    static Path file(String env) { return Path.of(env.split("=", 2)[1]); }
    public static void main(String[] args) throws Exception {
        Context c = new Context();
        c.tools = Files.readAllBytes(Path.of("tools.zip"));
        byte[] pairs = Files.readAllBytes(Path.of("expected.pairs"));
        List<String> initial = GenericProfile.envLines(c, "title");
        assert Files.readAllBytes(file(initial.get(0)))[0] == 1;
        assert Files.readAllBytes(file(initial.get(1)))[0] == 2;
        assert Arrays.equals(Files.readAllBytes(file(initial.get(2))), pairs) && initial.get(2).startsWith("DM_PROFILE_PAIRS=");
        assert Files.readAllBytes(file(initial.get(3)))[0] == 7 && initial.get(3).startsWith("DM_PROFILE_PROGRAMS=");
        assert Arrays.equals(Files.readAllBytes(file(initial.get(4))), Files.readAllBytes(Path.of("expected.manifest"))) && initial.get(4).startsWith("DM_PROFILE_MANIFEST=");
        // the pairs and the recorded programs are made once per installed APK, as the assets are copied once
        assert GenericProfile.envLines(c, "title").equals(initial) && c.opens == 4 && c.fds == 2;   // 3DECKER-NX: 4: the profile is compared each time
        Files.write(file(initial.get(0)), new byte[0]);   // 3DECKER-NX: a copy cut short, with the right time: made again
        file(initial.get(0)).toFile().setLastModified(c.pm.lastUpdateTime);
        GenericProfile.envLines(c, "title");
        assert Files.readAllBytes(file(initial.get(0))).length == 1;
        // a game whose profile has no pairs and no manifest: empty files, so no lists
        List<String> other = GenericProfile.envLines(c, "other");
        assert other.get(2).equals("DM_PROFILE_PAIRS=") && other.get(4).equals("DM_PROFILE_MANIFEST=") : other;

        c.pm.lastUpdateTime++;
        c.profile[0] = 3;
        c.seed = null;
        c.programs = null;
        c.stored = false;   // an APK that compressed tools.zip: read from its start
        List<String> updated = GenericProfile.envLines(c, "title");
        assert Files.readAllBytes(file(updated.get(0)))[0] == 3;
        assert updated.get(1).equals("DM_PROFILE_SEED=");
        assert Arrays.equals(Files.readAllBytes(file(updated.get(2))), pairs);
        assert updated.get(3).equals("DM_PROFILE_PROGRAMS=");
        assert Arrays.equals(Files.readAllBytes(file(updated.get(4))), Files.readAllBytes(Path.of("expected.manifest")));
        c.pm.lastUpdateTime++;
        c.tools = null;   // an APK without the packer's tools (-PnxPackEngine=fake): no list
        List<String> fake = GenericProfile.envLines(c, "title");
        assert fake.get(2).equals("DM_PROFILE_PAIRS=") && fake.get(4).equals("DM_PROFILE_MANIFEST=") : fake;
        c.tools = Files.readAllBytes(Path.of("tools.zip"));
        c.stored = true;

        // 3DECKER-NX: a mod's profile is of the form of the app's (magic and schema, the first eight bytes) and as long
        c.profile = new byte[]{1, 1, 1, 1, 1, 1, 1, 1, 3};
        Path pack = Files.createDirectory(Path.of("mod"));
        Path override = pack.resolve("profile.bin");
        Files.write(override, new byte[]{1, 1, 1, 1, 1, 1, 1, 1, 4});
        Path mod = file(GenericProfile.envLines(c, "title", pack.toFile()).get(0));
        assert Files.readAllBytes(mod)[8] == 4 && !mod.equals(file(updated.get(0)));
        Files.write(override, new byte[]{1, 1, 1, 1, 1, 1, 1, 1, 5});
        GenericProfile.envLines(c, "title", pack.toFile());
        assert Files.readAllBytes(mod)[8] == 5;
        // 3DECKER-NX: one of another size or schema is not given to the host: the app's own in the game's own pack, a clear stop in a build with mods
        for (byte[] stale : new byte[][] {{1, 1, 1, 1, 1, 1, 1, 1}, {1, 1, 1, 1, 2, 1, 1, 1, 5}, {}}) {
            Files.write(override, stale);
            assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "title", pack.toFile()).get(0))), c.profile);
        }
        Path variant = Files.createDirectory(Path.of("variant"));
        Files.copy(override, variant.resolve("profile.bin"));
        boolean stopped = false;
        try { GenericProfile.envLines(c, "title", variant.toFile()); } catch (java.io.IOException e) { stopped = e.getMessage().contains("Rebuild with mods"); }
        assert stopped;
        // one of a released version the host still reads (2.0.3's schema and size): a build with mods plays with it, the game's own pack with the app's
        c.profile = new byte[8728]; System.arraycopy(new byte[]{'R', 'P', 'N', 'P', 1, 1, 1, 1}, 0, c.profile, 0, 8);
        byte[] released = new byte[8712]; System.arraycopy(new byte[]{'R', 'P', 'N', 'P', 0x1a, (byte) 0xf4, (byte) 0xdb, (byte) 0x98, 6}, 0, released, 0, 9);
        Files.write(variant.resolve("profile.bin"), released); Files.write(override, released);
        assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "title", variant.toFile()).get(0))), released);
        assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "title", pack.toFile()).get(0))), c.profile);
        Files.write(variant.resolve("profile.bin"), Arrays.copyOf(released, 8704));   // its schema with another size
        stopped = false;
        try { GenericProfile.envLines(c, "title", variant.toFile()); } catch (java.io.IOException e) { stopped = true; }
        assert stopped;
        // a pack a remote APK built keeps its build kit's play files (<pack>/kit/)
        Path built = Files.createDirectories(Path.of("built/kit"));
        byte[] own = {'P', 'N', 'R', 'P', 1, 0, 0, 0, 10}, kept = {'P', 'N', 'R', 'P', 1, 0, 0, 0, 20}, later = {'P', 'N', 'R', 'P', 2, 0, 0, 0, 30};
        c.profile = own;
        c.pm.lastUpdateTime++;
        Files.write(built.resolve("profile.bin"), kept);
        Files.write(built.resolve("pairs.bin"), new byte[16]);
        // ... and a later bundled APK plays with its own, whatever the pack kept
        List<String> bundled = GenericProfile.envLines(c, "title", built.getParent().toFile());
        assert Arrays.equals(Files.readAllBytes(file(bundled.get(0))), own) && Arrays.equals(Files.readAllBytes(file(bundled.get(2))), pairs) : bundled;
        BuildConfig.NX_KITS = "remote";
        List<String> kit = GenericProfile.envLines(c, "title", built.getParent().toFile());
        assert file(kit.get(0)).equals(built.resolve("profile.bin")) && kit.get(1).equals("DM_PROFILE_SEED=") && file(kit.get(2)).equals(built.resolve("pairs.bin"))
                && kit.get(3).equals("DM_PROFILE_PROGRAMS=") : kit;
        // a newer remote APK whose host reads another form of the profile: its own profile, the kept pairs, so the game starts without a download
        c.profile = later;
        c.pm.lastUpdateTime++;
        List<String> newer = GenericProfile.envLines(c, "title", built.getParent().toFile());
        assert Arrays.equals(Files.readAllBytes(file(newer.get(0))), later) && file(newer.get(2)).equals(built.resolve("pairs.bin")) : newer;
        Files.write(built.resolve("profile.bin"), new byte[]{'P', 'N'});   // a cut one
        assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "title", built.getParent().toFile()).get(0))), later);
        // a mod's own profile.bin still comes first
        Files.write(built.getParent().resolve("profile.bin"), new byte[]{'P', 'N', 'R', 'P', 2, 0, 0, 0, 9});
        assert Files.readAllBytes(file(GenericProfile.envLines(c, "title", built.getParent().toFile()).get(0)))[8] == 9;
        // a pack a bundled APK built, in a remote one without its kit and without network: the APK's own profile, and the list the bundled APK made
        Path before = Files.createDirectories(Path.of("before"));
        List<String> moved = GenericProfile.envLines(c, "title", before.toFile());
        assert Arrays.equals(Files.readAllBytes(file(moved.get(0))), later) && Arrays.equals(Files.readAllBytes(file(moved.get(2))), pairs) : moved;
        assert GenericProfile.envLines(c, "never", before.toFile()).get(2).equals("DM_PROFILE_PAIRS=");   // never started there: no list, and it starts
        // C4: a game a build kit added has no play files in the APK: before its pack keeps them, the kit's (the packer's steps, PackService)
        Path kits = Files.createDirectories(Path.of("private/peanuts/kits"));
        try (java.util.zip.ZipOutputStream z = new java.util.zip.ZipOutputStream(Files.newOutputStream(kits.resolve("unchecked-added.zip")))) {
            z.putNextEntry(new java.util.zip.ZipEntry("profiles/added.profile.bin")); z.write(new byte[]{'P', 'N', 'R', 'P', 1, 0, 0, 0, 42}); z.closeEntry();
            z.putNextEntry(new java.util.zip.ZipEntry("profiles/added.seed")); z.write(new byte[]{43}); z.closeEntry();
        }
        byte[] apkProfile = c.profile;
        c.profile = null;
        List<String> added = GenericProfile.envLines(c, "added");
        assert Files.readAllBytes(file(added.get(0)))[8] == 42 && Files.readAllBytes(file(added.get(1)))[0] == 43 && added.get(3).equals("DM_PROFILE_PROGRAMS=") : added;
        boolean refused = false;
        try { GenericProfile.envLines(c, "nokit"); } catch (java.io.IOException e) { refused = e.getMessage().contains("missing a file"); }
        assert refused : "a game the APK lacks without its kit: the missing file, as before";
        c.profile = apkProfile;   // a game the APK has: its own files, as before, whatever kit is on the phone
        assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "added").get(0))), apkProfile);
        BuildConfig.NX_KITS = "bundled";
        // 3DECKER-NX: a bundled APK and a game it lacks, added by an unsigned kit; "title" is the APK's, with a kit file of its own left on the phone
        String id = "0100000000AAA000";
        BuildConfig.NX_PROFILES = "title\\tA game";
        for (String g : new String[] {id, "title"}) {
            try (java.util.zip.ZipOutputStream z = new java.util.zip.ZipOutputStream(Files.newOutputStream(kits.resolve("unsigned-" + g + ".zip")))) {
                z.putNextEntry(new java.util.zip.ZipEntry("profiles/" + g + ".profile.bin")); z.write(new byte[]{'F', 'R', 'O', 'M', 'K', 'I', 'T'}); z.closeEntry();
                z.putNextEntry(new java.util.zip.ZipEntry("profiles/" + g + ".seed")); z.write(new byte[]{44}); z.closeEntry();
            }
        }
        byte[] made = {'P', 'N', 'R', 'P', 2, 0, 0, 0, 55};   // what the phone makes before the build (PnkKit.makeProfile), of the app's form
        Files.write(kits.resolve("made-" + id + ".profile.bin"), made);
        c.profile = later;
        refused = false;
        try { GenericProfile.envLines(c, id); } catch (java.io.IOException e) { refused = e.getMessage().contains("missing a file"); }
        assert refused : "the switch off: the kit is not used";
        Files.write(kits.resolve("unsigned-allowed"), new byte[0]);
        List<String> first = GenericProfile.envLines(c, id);
        assert Arrays.equals(Files.readAllBytes(file(first.get(0))), made) && Files.readAllBytes(file(first.get(1)))[0] == 44 : first;
        assert Arrays.equals(Files.readAllBytes(file(GenericProfile.envLines(c, "title").get(0))), later) : "the APK's game: its own, whatever kit is there";
        Path mine = Files.createDirectories(Path.of("mine/kit"));
        Files.write(mine.resolve("profile.bin"), made);
        Files.write(mine.resolve("pairs.bin"), new byte[16]);
        List<String> play = GenericProfile.envLines(c, id, mine.getParent().toFile());
        assert file(play.get(0)).equals(mine.resolve("profile.bin")) && file(play.get(2)).equals(mine.resolve("pairs.bin")) : play;
        byte[] old = made.clone(); old[4] = 1;   // an app update changed the form of the profiles
        Files.write(mine.resolve("profile.bin"), old);
        refused = false;
        try { GenericProfile.envLines(c, id, mine.getParent().toFile()); } catch (java.io.IOException e) { refused = e.getMessage().contains("Prepare it again"); }
        assert refused : "an older form: prepared again, never given to the host";
        // an app update brings the game: its own files, whatever the pack kept
        BuildConfig.NX_PROFILES = "title\\tA game\\n" + id + "\\tNow in the app";
        List<String> now = GenericProfile.envLines(c, "title", mine.getParent().toFile());
        assert Arrays.equals(Files.readAllBytes(file(now.get(0))), later) : now;
        assert !dev.peanuts.build.Kits.takesKit(c, id) && dev.peanuts.build.Kits.kit(c, id) == null : "the app's wins";
        BuildConfig.NX_GENERIC_HOST = false;
        assert GenericProfile.envLines(c, "title", pack.toFile()).isEmpty();
    }
}''',
        }
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name, code in sources.items():
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding='utf-8', newline='')
            with zipfile.ZipFile(work / 'tools.zip', 'w', zipfile.ZIP_DEFLATED) as z:
                z.writestr('dm/games/other/game.tsv', 'name\tAnother game\n')
                z.writestr('dm/games/title/game.tsv', 'name\tA game\n')
                z.writestr('dm/games/title/pso_pairs.tsv', '00000000000000bb\t00000000000000aa\n')
                z.writestr('dm/games/title/shader_pairs.tsv', '# vertex\tpixel\n00000000000000aa\t00000000000000bb\n')
                # a recorded program (pso_manifest.tsv R row, a pso_skey of 440 bytes): vertex 00000000000000aa, pixel 00000000000000cc, single-sampled
                skey = bytearray(440); skey[0:18] = b'00000000000000aa_b'; skey[24:42] = b'00000000000000cc_b'; skey[49] = 1; skey[88 + 56] = 1
                z.writestr('dm/games/title/pso_manifest.tsv', '# seed list\nS\t00000000000000aa_b\t0\nR\t' + skey.hex() + '\n')
            (work / 'expected.manifest').write_bytes(bytes.fromhex('00000000000000aa' '00000000000000cc') + bytes(32) + bytes([2, 0, 0, 0, 1, 0, 0, 0]) + bytes(8))
            (work / 'expected.pairs').write_bytes(bytes.fromhex('00000000000000aa00000000000000bb' '00000000000000bb00000000000000aa'))
            build = ROOT / 'android/app/src/main/java/dev/peanuts/build'
            javarun.run(['javac', '-d', '.', *sources, *(build / n for n in ('GenericProfile.java', 'ProfilePairs.java', 'ProfileManifest.java', 'Kits.java', 'ModKits.java', 'KitNotes.java', 'BuildListener.java', 'BuildLogBundle.java', 'BuildLog.java', 'PnkKit.java', 'KitRow.java')),
                            *(build.parents[1] / 'nxnative/android' / n for n in ('PackedTable.java', 'PackedPairs.java', 'Streams.java', 'CleanLog.java', 'Feedback.java', 'GpuStop.java', 'ExitNotice.java', 'NewLines.java', 'SendOnce.java')), *(build.parent / 'mods' / n for n in ('ModPort.java', 'PortInstall.java', 'ModStore.java', 'Bflan.java', 'Bflyt.java', 'Bntx.java', 'Msbt.java', 'Sarc.java'))], cwd=work, check=True)
            javarun.run(['java', '-ea', 'Check'], cwd=work, check=True)


if __name__ == '__main__': unittest.main()
