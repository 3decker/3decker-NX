package dev.peanuts.build;

import android.content.Context;
import android.content.pm.PackageManager;
import android.content.res.AssetFileDescriptor;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Collections;
import java.util.List;

import dev.nxnative.android.BuildConfig;
import dev.nxnative.android.Streams;
import dev.peanuts.ui.Lang;

/** Makes the generic host's per-title APK assets, and the game's pairs and recorded programs from tools.zip, available as ordinary files to the game and pack processes. */
public final class GenericProfile {
    private GenericProfile() {}

    private static final String TOOLS = "pack/tools.zip";

    public static List<String> envLines(Context c, String titleId) throws IOException {
        return envLines(c, titleId, null);
    }

    /** A modded pack can supply its own module list in profile.bin. Its pipeline seed still comes from the APK. */
    public static List<String> envLines(Context c, String titleId, File packDir) throws IOException {
        if (!BuildConfig.NX_GENERIC_HOST || titleId == null || titleId.isEmpty()) return Collections.emptyList();
        File dir = new File(c.getFilesDir(), "peanuts/profiles");
        Files.createDirectories(dir.toPath());
        long installed;
        try {
            installed = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
        } catch (PackageManager.NameNotFoundException e) {
            installed = 0;   // Still usable. Refresh the assets on this launch.
        }

        File override = packDir == null ? null : new File(packDir, "profile.bin");
        boolean variant = override != null && ModdedBuild.isVariantPack(packDir);
        if (override != null && override.isFile() && !fits(c, titleId, override, variant)) {   // 3DECKER-NX: an older build with mods left it (#936): the host refuses it at the start
            if (variant) throw new IOException(Lang.format("This build with mods was made by another version of the app.") + " " + Lang.format("Tap Rebuild with mods in the game's Mods & Cheats area to make it again."));
            override = null;   // the game's own pack: the app's profile, as for a pack without one
        }
        boolean kept = plays(c, titleId, packDir);
        if (kept && madeForAnotherApp(c, titleId, packDir)) throw new IOException(Lang.format("This build was made by another version of the app. Prepare it again."));
        File[] kit = kept ? null : kitPlay(c, titleId, dir);   // PEANUTS: a game a build kit added (Kits.overlay), before its pack keeps the kit's: the APK has no play files of it
        File profile;
        if (override != null && override.isFile()) {
            try (InputStream in = new FileInputStream(override)) {
                profile = install(in, new File(dir, titleId + ".mod.profile.bin"), 0);
            }
        } else if (kept) {   // a remote build's own, from its build kit (a fix of the play files replaces it)
            profile = Kits.kept(packDir, Kits.PROFILE);
        } else if (kit != null) {
            profile = kit[0];
        } else {
            profile = asset(c, new File(dir, titleId + ".profile.bin"), installed, true);
        }
        File seed = kept ? Kits.kept(packDir, Kits.SEED) : kit != null ? kit[1] : asset(c, new File(dir, titleId + ".seed"), installed, false);
        // The game's programs (vertex and pixel shader pairs): their shader parts are compiled before the game starts (vka_pso.c pp_prepare).
        File pairs = pairs(c, new File(dir, titleId + ".pairs"), installed, titleId, packDir);
        File programs = kept ? Kits.kept(packDir, Kits.PROGRAMS) : kit != null ? kit[2] : asset(c, new File(dir, titleId + ".programs"), installed, false);
        // and the programs recorded in real play (pso_manifest.tsv's R rows), 64-byte records of the host's program list
        File manifest = manifest(c, new File(dir, titleId + ".manifest"), installed, titleId);
        return java.util.Arrays.asList("DM_PROFILE_PATH=" + profile.getPath(),
                "DM_PROFILE_SEED=" + (seed != null && seed.length() > 0 ? seed.getPath() : ""),
                "DM_PROFILE_PAIRS=" + (pairs != null && pairs.length() > 0 ? pairs.getPath() : ""),
                "DM_PROFILE_PROGRAMS=" + (programs != null && programs.length() > 0 ? programs.getPath() : ""),
                "DM_PROFILE_MANIFEST=" + (manifest != null && manifest.length() > 0 ? manifest.getPath() : ""));
    }

    /**
     * Whether the game plays with the files its build kept from its kit (&lt;pack&gt;/kit/). In a bundled app only a game it lacks (Kits.fromUnsignedKit): for its
     * own games its files are the newer ones whenever it comes after a remote one. In a remote app only while the kept profile has the form this app's host reads (profile_rt.h: magic and schema, its first eight
     * bytes; the host refuses any other): a newer app plays with its own, which every APK carries, until the pack has the newer kit's.
     */
    private static boolean plays(Context c, String titleId, File packDir) throws IOException {
        File f = Kits.kept(packDir, Kits.PROFILE);
        if (f == null || !Kits.takesKit(c, titleId)) return false;
        byte[] own;
        try (InputStream in = c.getAssets().open("profiles/" + titleId + ".profile.bin")) { own = form(in); }
        catch (FileNotFoundException e) { return true; }   // nothing else to play with
        try (InputStream in = new FileInputStream(f)) { return java.util.Arrays.equals(own, form(in)); }
    }

    /**
     * A game a build kit added (no profile.bin of it in the APK, Kits.overlay): its kit's profile.bin, seed and programs (null for one the kit lacks) as files, for the
     * packer's steps (PackService) and a start before the pack keeps them (Kits.keep). null for a game the APK has, or without its kit (asset then
     * says the file is missing, as before)
     */
    private static File[] kitPlay(Context c, String titleId, File dir) throws IOException {
        if (!Kits.takesKit(c, titleId)) return null;
        try (InputStream in = c.getAssets().open("profiles/" + titleId + ".profile.bin")) { return null; }   // the APK's own game: its assets, as before
        catch (FileNotFoundException e) { /* a game the APK lacks */ }
        File kit = Kits.kit(c, titleId);
        if (kit == null) return null;
        java.util.Map<String, byte[]> got = Kits.playFiles(kit, titleId);
        PnkKit.addMade(c, titleId, got);   // 3DECKER-NX: a game a .pnk kit added: made on the phone before its build
        if (!got.containsKey(Kits.PROFILE)) return null;
        String[] names = {Kits.PROFILE, Kits.SEED, Kits.PROGRAMS};
        File[] out = new File[3];
        for (int i = 0; i < 3; i++)
            if (got.containsKey(names[i])) out[i] = install(new ByteArrayInputStream(got.get(names[i])), new File(dir, titleId + ".kit." + names[i]), 0);
        return out;
    }

    /**
     * 3DECKER-NX: whether a pack's own profile.bin is one this app's host reads: the magic, the schema and the size of the app's own for the game (dm/peanuts/profile/profile_rt.c
     * refuses any other and the game ends at once). older: one of an earlier version the host still reads counts too, for a build with mods, which else has to be made again.
     * True for a game the APK has no profile of: nothing to compare with
     */
    public static boolean fits(Context c, String titleId, File own, boolean older) throws IOException {
        byte[] app;
        try (InputStream in = c.getAssets().open("profiles/" + titleId + ".profile.bin")) { app = Streams.readAll(in); }
        catch (FileNotFoundException e) { return true; }
        byte[] mine, now = form(new ByteArrayInputStream(app));
        try (InputStream in = new FileInputStream(own)) { mine = form(in); }
        if (own.length() == app.length && java.util.Arrays.equals(mine, now)) return true;
        if (!older || mine.length < 8 || now.length < 8) return false;
        java.nio.ByteBuffer m = java.nio.ByteBuffer.wrap(mine).order(java.nio.ByteOrder.LITTLE_ENDIAN), n = java.nio.ByteBuffer.wrap(now).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        if (m.getInt(0) != n.getInt(0)) return false;
        for (int[] o : OLDER) if (m.getInt(4) == o[0] && own.length() == o[1]) return true;
        return false;
    }

    /**
     * 3DECKER-NX: whether the profile.bin a build made for a game from an unsigned kit is of a form this app's host no longer reads (an app update since): the
     * APK has none of that game to fall back on, so it is prepared again. Compared as fits, with the APK's first game, whose form every game's shares
     */
    static boolean madeForAnotherApp(Context c, String titleId, File packDir) throws IOException {
        File own = Kits.fromUnsignedKit(c, titleId) ? Kits.kept(packDir, Kits.PROFILE) : null;
        int tab = BuildConfig.NX_PROFILES.indexOf('\t');
        return own != null && tab > 0 && !fits(c, BuildConfig.NX_PROFILES.substring(0, tab), own, true);
    }

    /** 3DECKER-NX: the profiles of versions 1.7.2, 1.9.2, 2.0.0, 2.0.3, 2.0.4, 2.0.5 and 2.1.6 on, {schema, size}, which the host still reads: OLDER in dm/peanuts/profile/gen_runtime_profile.py */
    private static final int[][] OLDER = {{0xfc124e27, 8696}, {0x4f6d7f8f, 8704}, {0x10909994, 8704}, {0x98dbf41a, 8712}, {0x8ff3bd42, 8728}, {0xf6f586e3, 8736}, {0x1766dcc8, 8752}};

    private static byte[] form(InputStream in) throws IOException {
        byte[] b = new byte[8];
        int n = 0;
        for (int k; n < b.length && (k = in.read(b, n, b.length - n)) > 0; ) n += k;
        return java.util.Arrays.copyOf(b, n);
    }

    /** A build in a bundled app: what an earlier remote app kept from a build kit (&lt;pack&gt;/kit/) is of the build it replaced */
    static void forget(File pack) {
        File d = pack == null ? null : new File(pack, Kits.PACK_KIT);
        File[] l = d == null ? null : d.listFiles();
        if (l == null) return;
        for (File f : l) f.delete();
        d.delete();
    }

    private static File asset(Context c, File dest, long installed, boolean required) throws IOException {
        // The install time also changes when a development APK reuses its version code.
        // 3DECKER-NX: the profile itself is compared with the APK's at every start: a copy cut short by a full disk or a phone that switched off has the right time too
        if (!required && installed > 0 && dest.isFile() && dest.lastModified() == installed) return dest;
        String path = "profiles/" + dest.getName();
        InputStream stream;
        try {
            stream = c.getAssets().open(path);
        } catch (FileNotFoundException e) {
            if (!required) return null;
            throw new IOException("This app version is missing a file it needs for this game. Install the app again, then tap Retry.\nNo generic host profile at assets/" + path, e);
        }
        try (InputStream in = stream) {
            if (!required) return install(in, dest, installed);
            byte[] own = Streams.readAll(in);
            if (dest.isFile() && dest.length() == own.length && java.util.Arrays.equals(Files.readAllBytes(dest.toPath()), own)) return dest;
            return install(new ByteArrayInputStream(own), dest, installed);
        }
    }

    /**
     * The game's pairs, made from its profile's tables in the APK's tools.zip (ProfilePairs) once per installed APK, as an asset is copied;
     * null in an APK without the packer's tools (-PnxPackEngine=fake). Empty when the profile has no pairs.
     */
    private static File pairs(Context c, File dest, long installed, String titleId, File packDir) throws IOException {
        if (Kits.takesKit(c, titleId)) {   // a remote APK's tools.zip has no tables (a bundled one none of a kit's game): the pairs its build kept in the pack, else the cached build kit's
            File kept = Kits.kept(packDir, Kits.PAIRS);
            if (kept != null) return kept;
            File kit = Kits.kit(c, titleId);
            if (kit == null) return dest.length() > 0 ? dest : null;   // built by an app that carried the tables: the list it made is still here
            try (FileInputStream in = new FileInputStream(kit)) {
                return install(new ByteArrayInputStream(ProfilePairs.fromZip(in.getChannel(), 0, kit.length(), titleId)), dest, 0);
            } catch (IOException e) {
                return null;   // a damaged kit in the cache: the game starts without the preparing list (its next build downloads the kit again)
            }
        }
        if (installed > 0 && dest.isFile() && dest.lastModified() == installed) return dest;
        byte[] bytes;
        try (AssetFileDescriptor fd = c.getAssets().openFd(TOOLS); FileInputStream in = fd.createInputStream()) {
            bytes = ProfilePairs.fromZip(in.getChannel(), fd.getStartOffset(), fd.getLength(), titleId);
        } catch (FileNotFoundException notStored) {
            // build.gradle stores the zips (noCompress), so this is an APK without tools.zip, or one that compressed it
            try (InputStream in = c.getAssets().open(TOOLS)) {
                bytes = ProfilePairs.fromStream(in, titleId);
            } catch (FileNotFoundException none) {
                return null;
            }
        }
        return install(new ByteArrayInputStream(bytes), dest, installed);
    }

    /**
     * The game's recorded programs, made from its profile's pso_manifest.tsv in the APK's tools.zip (ProfileManifest) once per installed APK, as the pairs are;
     * null in an APK without the packer's tools. Empty when the profile has no manifest or no row of it maps to a program. A remote APK's tools.zip has no
     * tables: made from the cached build kit, else the list an earlier launch made is kept.
     */
    private static File manifest(Context c, File dest, long installed, String titleId) throws IOException {
        if (Kits.takesKit(c, titleId)) {
            File kit = Kits.kit(c, titleId);
            if (kit == null) return dest.length() > 0 ? dest : null;
            try (FileInputStream in = new FileInputStream(kit)) {
                return install(new ByteArrayInputStream(ProfileManifest.fromZip(in.getChannel(), 0, kit.length(), titleId)), dest, 0);
            } catch (IOException e) {
                return null;   // a damaged kit in the cache: the game starts without these programs
            }
        }
        if (installed > 0 && dest.isFile() && dest.lastModified() == installed) return dest;
        byte[] bytes;
        try (AssetFileDescriptor fd = c.getAssets().openFd(TOOLS); FileInputStream in = fd.createInputStream()) {
            bytes = ProfileManifest.fromZip(in.getChannel(), fd.getStartOffset(), fd.getLength(), titleId);
        } catch (FileNotFoundException notStored) {
            try (InputStream in = c.getAssets().open(TOOLS)) {
                bytes = ProfileManifest.fromStream(in, titleId);
            } catch (FileNotFoundException none) {
                return null;
            }
        }
        return install(new ByteArrayInputStream(bytes), dest, installed);
    }

    private static File install(InputStream in, File dest, long installed) throws IOException {
        File tmp = File.createTempFile(dest.getName(), ".tmp", dest.getParentFile());
        try {
            Files.copy(in, tmp.toPath(), StandardCopyOption.REPLACE_EXISTING);
            if (installed > 0) tmp.setLastModified(installed);   // On failure the next launch copies it again.
            Files.move(tmp.toPath(), dest.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            return dest;
        } finally {
            Files.deleteIfExists(tmp.toPath());
        }
    }
}
