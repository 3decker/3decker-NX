package dev.nxnative.android;

/**
 * 3DECKER-NX: an unfinished Prepare another app left beside the game files (as dev.peanuts.build.OtherApp on the Switch 1 side). job.json sits beside the dump, where
 * every app that prepares the game finds it, and names the pack folder of the app that wrote it: Android/data/&lt;package&gt;/files/packs/&lt;game&gt;. No other app may write
 * there (Android answers "No such file or directory" or "Permission denied" for the package's folder), so that job can never go on here (reports #1127, #3255, #3403).
 */
final class OtherApp {
    private OtherApp() {}

    private static final String DATA = "/Android/data/";

    /** The package whose Android/data folder holds this path, null when the path is in no app's folder */
    static String owner(String path) {
        int i = path == null ? -1 : path.indexOf(DATA);
        if (i < 0) return null;
        String rest = path.substring(i + DATA.length());
        int s = rest.indexOf('/');
        String pkg = s < 0 ? rest : rest.substring(0, s);
        return pkg.isEmpty() ? null : pkg;
    }

    /** Whether this path is in another app's Android/data folder (a pack this app cannot write) */
    static boolean foreign(String path, String ownPackage) {
        String o = owner(path);
        return o != null && !o.equals(ownPackage);
    }
}
