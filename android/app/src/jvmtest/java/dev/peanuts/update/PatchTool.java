// 3DECKER-NX: applies a small update as the app does, for tools/release/make_patches.py and its test: <base> <patch> <sha256> <size> [<out>]; without out the APK is only checked
package dev.peanuts.update;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;

public final class PatchTool {
    public static void main(String[] a) throws Exception {
        long t = System.nanoTime();
        try (OutputStream out = a.length > 4 ? new FileOutputStream(a[4]) : OutputStream.nullOutputStream()) {
            Patch.apply(new File(a[0]), new File(a[1]), a[2], Long.parseLong(a[3]), out, null, () -> false);
        } catch (java.io.IOException e) { System.out.println(e.getMessage()); System.exit(1); }
        System.out.println("rebuilt byte for byte in " + (System.nanoTime() - t) / 1000000 + " ms");
    }
}
