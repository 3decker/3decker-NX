package dev.nxnative.android;

import java.io.File;
import java.util.Locale;

/**
 * 3DECKER-NX: why a folder picked in Add game holds no game the app can add, in the player's words (a user's report, 2026-12-19: "Games has no main.npdm
 * (base/exefs/, ...)" told them nothing). Looks at what is in the folder, a few levels down, and says what those files are and where they go. Pure Java.
 */
final class FolderHelp {
    private FolderHelp() {}

    static final class Seen { int files, switchFiles, archives, otherConsole, ds; }

    static Seen look(File dir) {
        Seen s = new Seen();
        walk(dir, 0, s);
        return s;
    }

    private static void walk(File dir, int depth, Seen s) {
        File[] fs = dir.listFiles();
        if (fs == null) return;
        for (File f : fs) {
            if (s.files > 5000) return;
            if (f.isDirectory()) { if (depth < 3 && !f.getName().startsWith(".")) walk(f, depth + 1, s); continue; }
            s.files++;
            String n = f.getName().toLowerCase(Locale.ROOT);
            if (n.matches(".*\\.(nsp|nsz|xci|xcz)")) s.switchFiles++;
            else if (n.matches(".*\\.(zip|rar|7z)(\\.\\d+)?|.*\\.part\\d+\\.rar")) s.archives++;
            else if (n.matches(".*\\.(3ds|cci|cia|cxi|iso|gcm|rvz|wia|wbfs|gcz|wua|wux|rpx)")) s.otherConsole++;
            else if (n.matches(".*\\.(nds|dsi)")) s.ds++;
        }
    }

    /** The message for a picked folder in which Add game found no game */
    static String words(File dir, Seen s, boolean es) {
        String where = dir.getName().isEmpty() ? dir.getPath() : dir.getName();
        StringBuilder b = new StringBuilder();
        if (s.switchFiles > 0) {
            b.append(es ? "En " + where + " hay " + s.switchFiles + " archivo(s) NSP o XCI. Esos no se agregan con este botón: los lee la Biblioteca con las claves de tu propia consola (prod.keys). Ve a Ajustes, Biblioteca, agrega esta carpeta como carpeta de juegos y toca Volver a buscar."
                    : where + " has " + s.switchFiles + " NSP or XCI file(s). Those are not added with this button: the Library reads them with your own console's keys (prod.keys). Go to Settings, Library, add this folder as a game folder and tap Rescan.");
        } else if (s.files == 0) {
            b.append(es ? where + " está vacía. Copia ahí los archivos de tus juegos (NSP, XCI o .nup) y vuelve a elegirla."
                    : where + " is empty. Copy your game files (NSP, XCI or .nup) there and pick it again.");
        } else {
            b.append(es ? "En " + where + " no hay ningún juego de Switch que la app pueda agregar (" + s.files + " archivo(s) revisados)."
                    : where + " holds no Switch game the app can add (" + s.files + " file(s) checked).");
        }
        if (s.archives > 0) b.append(es ? "\n\nHay " + s.archives + " archivo(s) comprimido(s) (.zip, .rar o .7z). Primero descomprímelos: dentro debe haber un NSP, XCI o la carpeta del juego."
                : "\n\nThere are " + s.archives + " compressed file(s) (.zip, .rar or .7z). Extract them first: inside there should be an NSP, XCI or the game's folder.");
        if (s.otherConsole > 0) b.append(es ? "\n\nHay " + s.otherConsole + " juego(s) de otra consola (3DS, GameCube, Wii o Wii U). Esos se abren en Consolas, con el botón de su consola."
                : "\n\nThere are " + s.otherConsole + " game(s) for another console (3DS, GameCube, Wii or Wii U). Those open under Consoles, with their console's button.");
        if (s.ds > 0) b.append(Nds.present()   // 3DECKER-NX: the app plays them, from All consoles
                ? (es ? "\n\nLos juegos de Nintendo DS (.nds) se agregan en Todas las consolas, en Carpetas de juegos de Nintendo DS." : "\n\nNintendo DS games (.nds) are added under All consoles, in Nintendo DS games folders.")
                : es ? "\n\nLos juegos de Nintendo DS (.nds) no corren en esta app." : "\n\nNintendo DS games (.nds) do not run in this app.");
        if (s.switchFiles == 0) b.append(es ? "\n\nTambién puedes elegir la carpeta de un juego ya extraído o su archivo .nup."
                : "\n\nYou can also pick an already extracted game's folder or its .nup file.");
        return b.toString();
    }
}
