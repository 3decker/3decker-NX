package dev.peanuts.ui;

import android.util.Log;

import dev.peanuts.importer.Native;

/**
 * The library's face of the importer (dev.peanuts.importer.Native: nximport.h through JNI). An APK built without libnximport.so has the class but its
 * library does not load: then every call answers "not available" and the library shows NSP/XCI files by their file names, without icons.
 * <p>
 * Native's static methods, as DESIGN-library.md lists them: int keys(String prodKeysPath); String probe(String file) → a JSON array of {title_id, app_id, kind
 * (0 base, 1 update, 2 dlc), version, name, publisher}; int icon(String file, String titleId, String outPng); int firmwareFonts(String dir, String outDir);
 * String lastError(). 0 is success for the int ones.
 */
public interface ImporterPort {
    boolean available();
    int keys(String prodKeysPath);
    String probe(String file);
    int icon(String file, String titleId, String outPng);
    int firmwareFonts(String firmwareDir, String outDir);
    String lastError();

    /** The importer when its class is in the APK and loads, else the stub */
    static ImporterPort get() { return Holder.PORT; }

    /** Loads the user's prod.keys into the importer once per process (probe/icon/writeNup need them); false when there is no keys file or it does not load */
    static boolean ensureKeys(android.content.Context c) {
        if (Holder.KEYS_OK) return true;
        java.io.File k = dev.peanuts.PeanutsPrefs.keysFile(c);
        if (!k.isFile() || !get().available()) return false;
        if (get().keys(k.getPath()) == 0) { Holder.KEYS_OK = true; return true; }
        android.util.Log.w("peanuts", "keys: " + get().lastError());
        return false;
    }

    final class Holder {
        static final ImporterPort PORT = make();
        static volatile boolean KEYS_OK;
        private Holder() {}
        private static ImporterPort make() {
            try {
                Native.load();   // its static initializer loads libnximport.so
                return new Direct();
            } catch (Throwable t) {   // UnsatisfiedLink from the static initializer (NoClassDefFound after it): the library is not in this build
                Log.i("peanuts", "importer not available: " + t);
                return new Stub();
            }
        }
    }

    /** No importer in this build */
    final class Stub implements ImporterPort {
        @Override public boolean available() { return false; }
        @Override public int keys(String p) { return -1; }
        @Override public String probe(String f) { return null; }
        @Override public int icon(String f, String t, String o) { return -1; }
        @Override public int firmwareFonts(String d, String o) { return -1; }
        @Override public String lastError() { return "importer not available in this build"; }
    }

    /** dev.peanuts.importer.Native, called directly; a call that throws answers as a failure (null, -1) with its reason in lastError() */
    final class Direct implements ImporterPort {
        private volatile String err = "";

        private interface Call<T> { T run(); }

        @Override public boolean available() { return true; }
        @Override public int keys(String p) { return callInt("keys", () -> Native.keys(p)); }
        @Override public String probe(String f) { return call("probe", () -> Native.probe(f)); }
        @Override public int icon(String f, String t, String o) { return callInt("icon", () -> Native.icon(f, t, o)); }
        @Override public int firmwareFonts(String d, String o) { return callInt("firmwareFonts", () -> Native.firmwareFonts(d, o)); }
        @Override public String lastError() {
            if (!err.isEmpty()) return err;
            String o = call("lastError", Native::lastError);
            return o == null ? "" : o;
        }

        private int callInt(String name, Call<Integer> c) { Integer o = call(name, c); return o == null ? -1 : o; }
        private <T> T call(String name, Call<T> c) {
            try { err = ""; return c.run(); }
            catch (Throwable t) { err = t.toString(); Log.w("peanuts", "importer " + name + ": " + t); return null; }
        }
    }
}
