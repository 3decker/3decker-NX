package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** 3DECKER-NX: puts the PSP core's own files where it reads them (Psp.prepare). No Android classes (JVM test) */
final class PspSystem {
    private PspSystem() {}

    interface Zip { InputStream open() throws IOException; }

    /** Written last: a copy that was cut short is made again */
    static final String STAMP = "3decker.txt";

    /** True when the files were written, false when this version's were there already. The player's own additions in the folder stay */
    static boolean unpack(Zip zip, String version, File dir) throws IOException {
        File stamp = new File(dir, STAMP);
        if (stamp.isFile() && version.equals(new String(Files.readAllBytes(stamp.toPath()), StandardCharsets.UTF_8))) return false;
        Files.createDirectories(dir.toPath());
        Files.deleteIfExists(stamp.toPath());
        String root = dir.getCanonicalPath() + File.separator;
        try (ZipInputStream in = new ZipInputStream(zip.open())) {
            byte[] b = new byte[1 << 16];
            for (ZipEntry e; (e = in.getNextEntry()) != null; ) {
                File f = new File(dir, e.getName());
                if (e.isDirectory() || !f.getCanonicalPath().startsWith(root)) continue;
                Files.createDirectories(f.getParentFile().toPath());
                try (FileOutputStream o = new FileOutputStream(f)) { for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n); }
            }
        }
        Files.write(stamp.toPath(), version.getBytes(StandardCharsets.UTF_8));
        return true;
    }
}
