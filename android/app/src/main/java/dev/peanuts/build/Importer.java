package dev.peanuts.build;

import java.io.File;
import java.util.List;

/**
 * The .nup importer's Java face (dev.peanuts.importer.Native, the JNI over dm/peanuts/import), called directly: its library (libnximport.so) is only in the
 * APKs built with it, so {@link #available()} loads it first and is false without it, and an NSP/XCI build says so.
 * <pre>
 *   static int keys(String prodKeys);  static String probe(String file);  static String lastError();
 *   static int writeNup(String out, String[] inputs, String baseTitleId, long update, String[] without, Native.Progress cb);  interface Progress { void on(String step, long done, long total); }
 * </pre>
 */
final class Importer {
    interface Progress { void on(String step, long done, long total); }

    private Importer() {}

    static boolean available() {
        try { dev.peanuts.importer.Native.load(); return true; } catch (Throwable t) { return false; }   // its static initializer loads libnximport.so
    }

    static String lastError() {
        try {
            String s = dev.peanuts.importer.Native.lastError();
            return s == null ? "" : s;
        } catch (Throwable t) {
            return "";
        }
    }

    /** 0 ok, else the importer's code (lastError says why) */
    static int keys(File prodKeys) throws ReflectiveOperationException {
        try { return dev.peanuts.importer.Native.keys(prodKeys.getPath()); }
        catch (LinkageError e) { throw new java.lang.reflect.InvocationTargetException(e, "keys"); }   // an importer without it: as the reflective call this was reported it
    }

    static String probe(File f) throws ReflectiveOperationException {
        String s;
        try { s = dev.peanuts.importer.Native.probe(f.getPath()); }
        catch (LinkageError e) { throw new java.lang.reflect.InvocationTargetException(e, "probe"); }
        return s == null ? "" : s;
    }

    /** Stop (on), or clear a Stop meant for an earlier import (off, before one starts). An older importer without it: nothing (Stop then waits for the end) */
    static void cancel(boolean on) {
        try { dev.peanuts.importer.Native.cancel(on); } catch (LinkageError t) { /* no such native method: the import runs to its end, as before */ }
    }

    /**
     * What an import of these files takes, from the probe (the importer loaded with keys): {the .nup's bytes (the CNMT's sizes of the titles of appId), the
     * bytes of solid compressed files it unpacks into a temporary file, the bytes of block ones it reads once more to check}. A file the probe cannot
     * size (an older importer, no title of appId in it) counts with its own length. An update or DLC that stays out (take) counts nothing
     */
    static long[] sizes(List<File> inputs, String appId, FileChoice take) {
        long[] s = new long[3];
        for (File f : inputs) {
            long nup = -1;
            try {
                org.json.JSONArray a = new org.json.JSONArray(probe(f));
                for (int i = 0; i < a.length(); i++) {
                    org.json.JSONObject o = a.getJSONObject(i);
                    if (!o.has("size") || !appId.equalsIgnoreCase(o.optString("app_id"))) continue;
                    nup = Math.max(0, nup);
                    if (!takes(take, o)) continue;
                    nup += o.optLong("size"); s[1] += o.optLong("unpack"); s[2] += o.optLong("check");
                }
            } catch (Exception | LinkageError t) { /* not sized: its length below */ }
            s[0] += nup >= 0 ? nup : f.length();
        }
        return s;
    }

    private static boolean takes(FileChoice take, org.json.JSONObject o) {
        int kind = o.optInt("kind");
        return kind == Reimport.UPDATE ? take.update(o.optLong("version")) : kind != Reimport.DLC || take.dlc(o.optString("title_id"));
    }

    /** The titles of appId these files hold (the importer loaded with keys); empty when one of them cannot be read */
    static List<Reimport.Part> parts(List<File> inputs, String appId) {
        List<Reimport.Part> out = new java.util.ArrayList<>();
        try {
            for (File f : inputs) {
                org.json.JSONArray a = new org.json.JSONArray(probe(f));
                for (int i = 0; i < a.length(); i++) {
                    org.json.JSONObject o = a.getJSONObject(i);
                    if (appId.equalsIgnoreCase(o.optString("app_id"))) out.add(new Reimport.Part(o.optInt("kind"), o.optString("title_id"), o.optLong("version"), f));
                }
            }
        } catch (Exception | LinkageError t) { return new java.util.ArrayList<>(); }
        return out;
    }

    static int writeNup(File out, List<File> inputs, String baseTitleId, FileChoice take, Progress cb) throws ReflectiveOperationException {
        // A direct call: the callback must be a real class implementing Native.Progress (ART's CheckJNI aborts a CallVoidMethod on a java.lang.reflect.Proxy)
        String[] in = new String[inputs.size()];
        for (int i = 0; i < in.length; i++) in[i] = inputs.get(i).getPath();
        return dev.peanuts.importer.Native.writeNup(out.getPath(), in, baseTitleId, take.update, take.without.toArray(new String[0]), (step, done, total) -> cb.on(step, done, total));
    }

    /**
     * 3DECKER-NX (issue #157): what a failed writeNup's file is, when its first checksums did not match (Compressed.AS_MADE, ALTERED; else 0: nothing to compare,
     * stopped, or an importer without it). On the writeNup's own thread; it reads that one part of the file whole, and cancel() stops it
     */
    static int checkWhole(Progress cb) {
        try { return Math.max(0, dev.peanuts.importer.Native.checkWhole((step, done, total) -> cb.on(step, done, total))); }
        catch (LinkageError e) { return 0; }
    }

    static int extractExefs(File outDir, List<File> inputs, String baseTitleId, Progress cb) throws ReflectiveOperationException {
        String[] in = new String[inputs.size()];
        for (int i = 0; i < in.length; i++) in[i] = inputs.get(i).getPath();
        return dev.peanuts.importer.Native.extractExefs(outDir.getPath(), in, baseTitleId, cb == null ? null : (step, done, total) -> cb.on(step, done, total));
    }
}
