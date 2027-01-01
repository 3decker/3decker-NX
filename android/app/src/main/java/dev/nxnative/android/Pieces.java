package dev.nxnative.android;
// 3DECKER-NX: new file

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import dalvik.system.BaseDexClassLoader;

/**
 * The consoles that may be an APK of their own beside the base (android/app/pieces.tsv, tools/release/cut_pieces.py): whether one is installed. It is asked of the class loader,
 * which looks in the base and in every split of this process, so that the full APK, which has them all, needs no word of its own. A piece added or taken out counts in a new process
 */
final class Pieces {
    private Pieces() {}

    private static final Map<String, Boolean> HAVE = new ConcurrentHashMap<>();

    /** Switch 1's engine (one host for every game); an APK with a host for each game has no pieces */
    static boolean switch1() { return !BuildConfig.NX_GENERIC_HOST || has("libnxhost.so"); }

    static final String NO_SWITCH1 = "Switch is not in your app. Add it in Settings, Installed consoles.";

    /** library: libNAME.so */
    static boolean has(String library) { return HAVE.computeIfAbsent(library, Pieces::find); }

    private static boolean find(String library) {
        ClassLoader l = Pieces.class.getClassLoader();
        return !(l instanceof BaseDexClassLoader) || ((BaseDexClassLoader) l).findLibrary(library.substring(3, library.length() - 3)) != null;
    }
}
