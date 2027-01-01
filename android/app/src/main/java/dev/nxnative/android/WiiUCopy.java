package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;

/**
 * 3DECKER-NX: the Wii U saves and settings.xml as they were before another Cemu first runs on them, copied once to {@code <app storage>/backups/wiiu-before-<engine>/}. The engine
 * says its name in an asset of its library ({@link #ASSET}, android/wiiulib/next); 0.5 has none, and then nothing is read, copied or written. Where the copy is done,
 * {@link #MARK} in Cemu's folder holds the name, so it is one look at each later start. Nothing in Cemu's folder is moved or changed, and a copy is never written over nor deleted here.
 * <p>
 * It runs in Cemu's own processes before Cemu starts (WiiU.copyFirst). The saves are copied whole or not at all: into a .part folder, each file's length looked at, then renamed.
 * WiiUCopyJvmTest runs it (dm/tools/tests/test_android_wiiu_next.py)
 */
final class WiiUCopy {
    private WiiUCopy() {}

    static final String ASSET = "wiiu-engine.txt", MARK = "3decker-engine.txt", SAVES = "mlc01/usr/save", SETTINGS = "settings.xml";
    static final long ROOM = 200L << 20;   // what stays free after the copy

    enum Outcome { SAME, NOTHING, COPIED, THERE, NO_ROOM, FAILED }

    /** engine: the asset's text; cemu: Cemu's folder; backups: where the copy goes. FAILED and NO_ROOM leave no mark: the next start tries again */
    static Outcome run(String engine, File cemu, File backups, long free) {
        String name = engine == null ? "" : engine.trim();
        if (!name.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,39}")) return Outcome.SAME;
        File mark = new File(cemu, MARK);
        if (name.equals(read(mark))) return Outcome.SAME;
        File saves = new File(cemu, SAVES), settings = new File(cemu, SETTINGS), to = new File(backups, "wiiu-before-" + name);
        try {
            if (!saves.isDirectory() && !settings.isFile()) { mark(mark, name); return Outcome.NOTHING; }   // a new install
            Files.createDirectories(backups.toPath());
            try (RandomAccessFile f = new RandomAccessFile(new File(backups, ".wiiu-copy.lock"), "rw"); FileLock l = f.getChannel().lock()) {   // Cemu has two processes
                if (!l.isValid()) return Outcome.FAILED;
                if (name.equals(read(mark))) return Outcome.SAME;
                if (to.exists()) { mark(mark, name); return Outcome.THERE; }   // it was made, and the app was closed before the mark
                File part = new File(backups, to.getName() + ".part");
                delete(part);
                long[] need = {settings.isFile() ? settings.length() : 0};
                if (saves.isDirectory()) Files.walkFileTree(saves.toPath(), new SimpleFileVisitor<Path>() {
                    @Override public FileVisitResult visitFile(Path p, BasicFileAttributes a) { need[0] += a.size(); return FileVisitResult.CONTINUE; }
                });
                if (free < need[0] + ROOM) return Outcome.NO_ROOM;
                boolean done = false;
                try {
                    Files.createDirectories(part.toPath());
                    if (saves.isDirectory()) tree(saves.toPath(), new File(part, SAVES).toPath());
                    if (settings.isFile()) one(settings.toPath(), new File(part, SETTINGS).toPath());
                    Files.move(part.toPath(), to.toPath(), StandardCopyOption.ATOMIC_MOVE);
                    done = true;
                } finally { if (!done) delete(part); }
                mark(mark, name);
                return Outcome.COPIED;
            }
        } catch (IOException | RuntimeException e) { return Outcome.FAILED; }
    }

    private static void tree(Path from, Path to) throws IOException {
        Files.walkFileTree(from, new SimpleFileVisitor<Path>() {
            @Override public FileVisitResult preVisitDirectory(Path d, BasicFileAttributes a) throws IOException { Files.createDirectories(to.resolve(from.relativize(d).toString())); return FileVisitResult.CONTINUE; }
            @Override public FileVisitResult visitFile(Path p, BasicFileAttributes a) throws IOException { one(p, to.resolve(from.relativize(p).toString())); return FileVisitResult.CONTINUE; }
        });
    }

    private static void one(Path from, Path to) throws IOException {
        try (FileInputStream in = new FileInputStream(from.toFile()); FileOutputStream out = new FileOutputStream(to.toFile())) {
            byte[] b = new byte[1 << 16];
            long n = 0;
            for (int r; (r = in.read(b)) > 0; n += r) out.write(b, 0, r);
            out.getFD().sync();
            if (n != Files.size(from) || n != Files.size(to)) throw new IOException("a file's length");
        }
        try { Files.setLastModifiedTime(to, Files.getLastModifiedTime(from)); } catch (IOException e) { }   // a storage that keeps no times: the saves are what counts
    }

    private static String read(File f) {
        try { return f.isFile() && f.length() < 200 ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).trim() : null; } catch (IOException e) { return null; }
    }

    private static void mark(File f, String name) throws IOException {
        Files.createDirectories(f.getParentFile().toPath());
        File t = new File(f.getPath() + ".tmp");
        Files.write(t.toPath(), (name + "\n").getBytes(StandardCharsets.UTF_8));
        Files.move(t.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
    }

    private static void delete(File f) throws IOException {
        if (!f.exists()) return;
        Files.walkFileTree(f.toPath(), new SimpleFileVisitor<Path>() {
            @Override public FileVisitResult visitFile(Path p, BasicFileAttributes a) throws IOException { Files.delete(p); return FileVisitResult.CONTINUE; }
            @Override public FileVisitResult postVisitDirectory(Path d, IOException e) throws IOException { if (e != null) throw e; Files.delete(d); return FileVisitResult.CONTINUE; }
        });
    }
}
