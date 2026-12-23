package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/** SaveStore.beyond (which automatic backups go) off Android: argv[0] is an empty folder */
public final class AutoBackupPruneJvmTest {
    private static final String U = "0123456789abcdef0123456789abcdef";

    private static void backup(File dir, String name, String user) throws Exception {
        if (!new File(dir, name).mkdirs()) throw new AssertionError(name);
        SaveStore.Manifest m = new SaveStore.Manifest();
        m.source = "/x/saves/0100000000010000" + (user.isEmpty() ? "" : "_user_" + user);
        SaveStore.writeManifest(m, new File(dir, name + SaveStore.MANIFEST));
    }

    public static void main(String[] a) throws Exception {
        File dir = new File(a[0]);
        for (int i = 1; i <= 7; i++) backup(dir, "2026120" + i + "-100000-auto", "");      // the first user plays every day
        for (int i = 1; i <= 2; i++) backup(dir, "2026110" + i + "-100000-auto", U);        // another user played a month ago
        backup(dir, "20260101-100000", "");                                                   // the player's own backup
        List<String> gone = new ArrayList<>();
        for (SaveStore.Backup b : SaveStore.beyond(dir, "-auto", 5)) gone.add(b.name);
        if (!gone.equals(List.of("20261202-100000-auto", "20261201-100000-auto"))) throw new AssertionError("gone: " + gone);
        Files.write(new File(dir, "done").toPath(), "ok".getBytes(StandardCharsets.UTF_8));
        System.out.println("ok");
    }
}
