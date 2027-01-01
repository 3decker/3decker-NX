package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Environment;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * 3DECKER-NX: Settings › Help › Check my game files: every game file in the Library's folders, Download and Games (four folders deep) through FileCheck,
 * and the damaged ones listed with what to do. Needs All files access (the folders are read by path).
 */
final class GameFileScan {
    private GameFileScan() {}

    private static final String EXTS = "nup|nsp|nsz|xci|xcz|3ds|cci|cxi|cia|rvz|wia|wbfs|gcz|iso|gcm|nds|dsi";

    static void open(Activity a) {
        boolean es = dev.peanuts.ui.Lang.spanish(a);
        if (!Compat.allFiles()) {
            new dev.peanuts.ui.Sheet(a).setTitle(es ? "Revisar mis juegos" : "Check my game files")
                    .setMessage(es ? "Hace falta el acceso a todos los archivos para leer tus carpetas." : "All files access is needed to read your folders.")
                    .setPositiveButton("OK", null).show();
            return;
        }
        AlertDialog wait = new dev.peanuts.ui.Sheet(a).setTitle(es ? "Revisando tus juegos" : "Checking your games")
                .setMessage(es ? "Lee un trozo de cada archivo de juego. Puede tardar un minuto." : "It reads a piece of each game file. It may take a minute.")
                .setCancelable(false).show();
        new Thread(() -> {
            Set<File> roots = new LinkedHashSet<>();
            for (String d : dev.peanuts.folders.FolderKinds.GAMES.list(a)) roots.add(new File(d));
            for (String d : dev.peanuts.folders.FolderKinds.ADDONS.list(a)) roots.add(new File(d));
            File sd = Environment.getExternalStorageDirectory();
            roots.add(new File(sd, Environment.DIRECTORY_DOWNLOADS));
            roots.add(new File(sd, "Games"));
            List<File> files = new ArrayList<>();
            Set<String> seen = new LinkedHashSet<>();
            for (File r : roots) walk(r, 0, files, seen);
            List<String> bad = new ArrayList<>();
            for (File f : files) {
                String w = FileCheck.words(FileCheck.check(f), f.getName(), es);
                if (w != null) bad.add(w + "\n(" + f.getParent() + ")");
            }
            a.runOnUiThread(() -> {
                try { wait.dismiss(); } catch (RuntimeException ignored) { /* its window went */ }
                if (a.isFinishing()) return;
                String msg = bad.isEmpty()
                        ? (es ? files.size() + " archivos de juego revisados: ninguno tiene problemas." : files.size() + " game files checked: none has a problem.")
                        : (es ? bad.size() + " de " + files.size() + " archivos tienen un problema:\n\n" : bad.size() + " of " + files.size() + " files have a problem:\n\n") + String.join("\n\n", bad);
                new dev.peanuts.ui.Sheet(a).setTitle(es ? "Revisar mis juegos" : "Check my game files").setMessage(es ? msg : dev.peanuts.ui.Lang.any(a, msg)).setPositiveButton("OK", null).show();   // asked for here: three damaged files pass the 600 characters Lang translates on the screen
            });
        }, "nx-filescan").start();
    }

    private static void walk(File d, int depth, List<File> out, Set<String> seen) {
        File[] kids = d.listFiles();
        if (kids == null || depth > 4) return;
        try { if (!seen.add(d.getCanonicalPath())) return; } catch (java.io.IOException e) { return; }
        for (File k : kids) {
            if (k.getName().startsWith(".")) continue;
            if (k.isDirectory()) { if (!k.getName().equals("Android")) walk(k, depth + 1, out, seen); }
            else if (FileCheck.ext(k.getName()).matches(EXTS) && k.length() > 0x400) out.add(k);
        }
    }
}
