package dev.nxnative.android;

import java.io.File;

/**
 * 3DECKER-NX: a game's old pipeline caches go away by themselves, so changing GPU drivers does not leave hundreds of MB behind. In the game's temp folder:
 * <ul>
 *   <li>vk_pipelines[-driver].bin without the current generation (vka_fpenv.h VKA_PCACHE_GEN "-fp0") is never read again: removed</li>
 *   <li>a driver's cache (vk_pipelines-…-fp0.bin, its .lib, guest_vk_pipelines-….bin) not written for 45 days while another driver's cache of the same kind was
 *   written since: removed (the driver is not in use for this game any more). The newest cache of each kind always stays</li>
 * </ul>
 * Pipeline lists (.keys) and everything else stay. No Android classes: the JVM test drives it
 */
final class CacheTidy {
    private CacheTidy() {}

    static final long OLD_MS = 45L * 24 * 3600 * 1000;

    /** The kind of a cache file (files of one kind compete), null for files that are not a pipeline cache */
    static String kind(String n) {
        if (n.startsWith("guest_vk_pipelines") && n.endsWith(".bin")) return "guest";
        if (n.startsWith("vk_pipelines") && (n.endsWith(".bin") || n.endsWith(".bin.lib"))) return n.endsWith(".lib") ? "lib" : "bin";
        return null;
    }

    /** A replay cache from before the "-fp0" generation (never read again) */
    static boolean oldGeneration(String n) {
        String k = kind(n);
        if (k == null || k.equals("guest")) return false;
        String base = n.endsWith(".lib") ? n.substring(0, n.length() - 4) : n;
        return !base.endsWith("-fp0.bin");
    }

    /** Removes what goes from dir; the bytes freed */
    static long tidy(File dir, long now) {
        File[] fs = dir.listFiles();
        if (fs == null) return 0;
        java.util.Map<String, Long> newest = new java.util.HashMap<>();
        for (File f : fs) {
            String k = kind(f.getName());
            if (k != null && !oldGeneration(f.getName())) newest.merge(k, f.lastModified(), Math::max);
        }
        long freed = 0;
        for (File f : fs) {
            String n = f.getName(), k = kind(n);
            if (k == null || !f.isFile()) continue;
            boolean go = oldGeneration(n);
            Long top = newest.get(k);
            if (!go && top != null && f.lastModified() < top && now - f.lastModified() > OLD_MS) go = true;
            long len = f.length();
            if (go && f.delete()) freed += len;
        }
        return freed;
    }
}
