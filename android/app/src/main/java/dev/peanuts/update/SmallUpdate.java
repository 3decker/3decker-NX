package dev.peanuts.update;
// 3DECKER-NX: new file

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * An update by a {@link Patch}: which one of a release fits the installed APK, its download (ApkDownload, in a folder of its own) and the whole APK it makes, which ends where
 * a whole download ends ({@link ApkDownload#apk}), so that everything after it is the same: ApkCheck, the backup of the saves, Android's installer. What the patch cannot do is
 * a Problem PATCH, whose button downloads the whole version; the player sees its size first. No Android classes (UpdateJvmTest).
 */
final class SmallUpdate {
    private SmallUpdate() {}

    /** update-[flavor-]FROM-to-TO-(the first 16 hex digits of the installed APK's SHA-256).patch: after the APKs in a release's list, and no .apk for the older apps */
    private static final Pattern NAME = Pattern.compile("update-(?:[a-z]+-)?[0-9.]{5,40}-to-[0-9.]{5,40}-([0-9a-f]{16})\\.patch");

    static boolean named(String name) { return name != null && NAME.matcher(name).matches(); }

    /** The patch made from the APK with this SHA-256, when it is worth it; null when there is none */
    static ApkDownload.Want pick(List<ApkDownload.Want> patches, ApkDownload.Want apk, String installed) {
        if (patches == null || installed == null || apk.sha256 == null) return null;
        for (ApkDownload.Want w : patches) {
            Matcher m = NAME.matcher(w.name);
            if (m.matches() && installed.startsWith(m.group(1)) && w.sha256 != null && w.sha256.matches("[0-9a-f]{64}") && w.size > Patch.HEAD && w.size < apk.size) return w;
        }
        return null;
    }

    static File build(File dir) { return new File(dir, "update.build"); }

    /** Space it needs: the rest of the patch, the APK it makes, the copy Android makes of it */
    static long need(ApkDownload.Want patch, ApkDownload.Want apk, long have) { return patch.size - have + ApkDownload.need(apk, 0); }

    /** The whole APK in dir, checked. patchDir: the patch's folder, empty after it. building: told that the download is over and how far the APK is */
    static File run(File dir, File patchDir, ApkDownload.Want patch, ApkDownload.Want apk, File base, Predicate<String> host, ApkDownload.Web web, ApkDownload.Device d,
                    ApkDownload.Progress p, ApkDownload.Progress building, BooleanSupplier stop) throws Problem {
        if (apk.sha256 == null || !apk.sha256.matches("[0-9a-f]{64}") || apk.size <= 0 || apk.size > ApkDownload.MAX) throw Problem.patch(apk.size, "the release's APK cannot be checked");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new Problem(Problem.Why.NOT_WRITTEN, "cannot make " + dir);
        File out = build(dir);
        out.delete();   // of a start that ended halfway
        if (ApkDownload.same(ApkDownload.kept(dir), apk) && ApkDownload.apk(dir).length() == apk.size) {   // stopped just as it was done
            try { if (ApkDownload.sha(ApkDownload.apk(dir), apk.size, null, stop).equals(apk.sha256)) return ApkDownload.apk(dir); }
            catch (Problem e) { throw e; }
            catch (IOException e) { /* not readable: made again */ }
            ApkDownload.apk(dir).delete();
        }
        long have = ApkDownload.have(patchDir, patch), need = need(patch, apk, have), free = d.free();
        if (free < need) throw free >= ApkDownload.need(apk, ApkDownload.have(dir, apk)) ? Problem.patch(apk.size, "room for the whole APK only") : Problem.space(need, free);
        File got;
        try { got = ApkDownload.run(patchDir, patch, host, web, d, p, stop); }
        catch (Problem e) {
            switch (e.why) {
                case GONE: case MISMATCH: case NO_CHECKSUM: case TOO_BIG: throw Problem.patch(apk.size, e.getMessage());
                default: throw e;   // the network, the space or the player: the same for the whole APK, and what came is kept
            }
        }
        boolean done = false;
        try {
            building.at(0, apk.size);
            try (FileOutputStream o = new FileOutputStream(out)) {
                Patch.apply(base, got, apk.sha256, apk.size, o, building, stop);
                try { o.getFD().sync(); } catch (IOException e) { throw ApkDownload.full(e, 0); }
            }
            File whole = ApkDownload.take(dir, apk, out);
            done = true;
            ApkDownload.clear(patchDir);
            return whole;
        }
        catch (Problem e) { throw e; }
        catch (IOException | RuntimeException e) { throw Problem.patch(apk.size, e.toString()); }
        finally { if (!done) out.delete(); }
    }
}
