package dev.nxnative.android;

import android.app.Activity;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the first time Home's GC / Wii, Wii U or 3DS button is tapped, a short page before that emulator opens: what it runs, which files it reads, that they
 * must be the player's own dumps, and where its "add games folder" button is. Once per console (Prefs "console_intro_&lt;key&gt;"); Continue opens the emulator.
 * Nothing here says where to get games or keys (AGENTS.md).
 */
final class ConsoleIntro {
    private ConsoleIntro() {}

    static final String GC = "gc", WIIU = "wiiu", N3DS = "3ds";

    static String title(String key, boolean es) {
        switch (key) {
            case GC: return es ? "GameCube y Wii" : "GameCube and Wii";
            case WIIU: return "Wii U";
            default: return "Nintendo 3DS";
        }
    }

    /** The page's words (pure, for the JVM test) */
    static String text(String key, boolean es) {
        String files, add, extra = "";
        switch (key) {
            case GC:
                files = es ? "Lee juegos en .iso, .rvz, .gcz, .wbfs, .ciso y .wia, y canales en .wad." : "It reads games as .iso, .rvz, .gcz, .wbfs, .ciso and .wia, and channels as .wad.";
                add = es ? "En la siguiente pantalla toca el botón + de arriba y elige la carpeta donde tienes tus juegos." : "On the next screen, tap the + button at the top and pick the folder with your games.";
                break;
            case WIIU:
                files = es ? "Lee carpetas de juegos descifrados (con code, content y meta dentro), archivos .wua y .wuhb. Los .wud y .wux cifrados necesitan el keys.txt de tu propia consola en la carpeta de Cemu."
                        : "It reads decrypted game folders (with code, content and meta inside), .wua and .wuhb files. Encrypted .wud and .wux need your own console's keys.txt in Cemu's folder.";
                add = es ? "En la siguiente pantalla toca Agregar carpeta de juegos (Add games folder) y elige la carpeta donde tienes tus juegos." : "On the next screen, tap Add games folder and pick the folder with your games.";
                extra = es ? "\n\nWii U necesita Android 11 o más." : "\n\nWii U needs Android 11 or newer.";
                break;
            default:
                files = es ? "Lee juegos descifrados en .3ds, .cci, .cxi y homebrew .3dsx. Los .cia se instalan desde su menú (Install CIA)."
                        : "It reads decrypted .3ds, .cci and .cxi games and .3dsx homebrew. A .cia is installed from its menu (Install CIA).";
                add = es ? "En la siguiente pantalla toca Agregar carpeta de juegos (Add games folder) y elige la carpeta donde tienes tus juegos." : "On the next screen, tap Add games folder and pick the folder with your games.";
        }
        String who = key.equals(GC) ? "Dolphin" : key.equals(WIIU) ? "Cemu" : "Azahar";
        String head = es ? who + " corre estos juegos dentro de 3decker-NX, con sus propias pantallas y ajustes." : who + " runs these games inside 3decker-NX, with its own screens and settings.";
        String own = es ? "Los juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos." : "Games must be dumps of games you own. The app neither comes with games nor downloads them.";
        return head + "\n\n" + files + "\n\n" + own + "\n\n" + add + extra;
    }

    private static String pref(String key) { return "console_intro_" + key; }

    /** Home's console button: the page the first time, else the emulator at once */
    static void open(Activity a, String key, Runnable go) {
        if (Prefs.of(a).getBoolean(pref(key), false)) { go.run(); return; }
        boolean es = Lang.spanish(a);
        new dev.peanuts.ui.Sheet(a).setTitle(title(key, es)).setMessage(text(key, es))
                .setPositiveButton(es ? "Continuar" : "Continue", (d, w) -> { Prefs.of(a).edit().putBoolean(pref(key), true).apply(); go.run(); })
                .setNegativeButton(es ? "Ahora no" : "Not now", null)
                .show();
    }
}
