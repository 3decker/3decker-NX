package dev.nxnative.android;

import android.app.Activity;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the first time Home's GC / Wii, Wii U, 3DS or Switch 2 button (or Home's Add game, for Switch) is tapped, a short page before that emulator opens: what it runs, which files it reads, that they
 * must be the player's own dumps, and where its "add games folder" button is. Once per console (Prefs "console_intro_&lt;key&gt;"); Continue opens the emulator.
 * Nothing here says where to get games or keys (AGENTS.md).
 */
final class ConsoleIntro {
    private ConsoleIntro() {}

    static final String GC = "gc", WIIU = "wiiu", N3DS = "3ds", SWITCH = "switch", SWITCH2 = "switch2";

    static String title(String key, boolean es) {
        switch (key) {
            case SWITCH: return es ? "Agregar un juego de Switch" : "Adding a Switch game";
            case SWITCH2: return "Switch 2";
            case GC: return es ? "GameCube y Wii" : "GameCube and Wii";
            case WIIU: return "Wii U";
            default: return "Nintendo 3DS";
        }
    }

    /**
     * Switch 1 and Switch 2: which files a game can be, and that a .nup is used as it is, so it must already hold the update the game needs (the build of a
     * .nup made without it stops at an untested version: a player's Super Mario Galaxy, base 1.0.0 in the .nup, its 1.3.1 update beside it)
     */
    static String switchText(boolean two, boolean es) {
        String head = two
                ? (es ? "Asterwake corre los juegos de Switch 2 dentro de 3decker-NX, con su propia lista, ajustes y compilaciones." : "Asterwake runs Switch 2 games inside 3decker-NX, with its own list, settings and builds.")
                : (es ? "3decker-NX compila cada juego de Switch para tu teléfono la primera vez, y luego lo juega." : "3decker-NX builds each Switch game for your phone the first time, then plays it.");
        String files = es ? "Un juego puede ser un .nsp, .nsz, .xci, .xcz, un .nup o una carpeta de dump."
                : "A game can be an .nsp, .nsz, .xci or .xcz, a .nup, or a dump folder.";
        String update = es ? "Actualizaciones: un .nup se usa tal como está, así que ya debe traer adentro la actualización que pide el juego (la página del juego dice cuál). "
                        + "Si tu .nup no la trae, usa el NSP o XCI base junto con el NSP de la actualización (y de sus DLC): la app arma un .nup nuevo con todo adentro. "
                        + "Si ya tienes un .nup sin la actualización, en la página del juego toca Importar de nuevo, en Más opciones."
                : "Updates: a .nup is used as it is, so it must already hold the update the game needs (the game page says which). "
                        + "If your .nup does not, use the base NSP or XCI together with the update's NSP (and its DLC): the app makes a new .nup with all of them in it. "
                        + "If you already have a .nup without the update, tap Import again under More ways on the game page.";
        String own = es ? "Los juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos." : "Games must be dumps of games you own. The app neither comes with games nor downloads them.";
        return head + "\n\n" + files + "\n\n" + update + "\n\n" + own;
    }

    /** The page's words (pure, for the JVM test) */
    static String text(String key, boolean es) {
        if (SWITCH.equals(key) || SWITCH2.equals(key)) return switchText(SWITCH2.equals(key), es);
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
                files = es ? "Lee juegos descifrados en .3ds, .cci, .cxi y homebrew .3dsx: esos aparecen solos en la lista de la carpeta."
                        + "\n\nUn .cia no aparece en la lista: primero se instala. En la pantalla del 3DS toca el menú, luego Install CIA (Instalar CIA), y elige el archivo. Al terminar, el juego aparece en la lista. Un .cia o .3ds cifrado (aunque sea solo su manual) necesita las claves de tu propia 3DS: tu aes_keys.txt en la carpeta sysdata de Azahar. Los juegos de Nintendo DS (.nds) no corren aquí."
                        : "It reads decrypted .3ds, .cci and .cxi games and .3dsx homebrew: those show in the folder's list by themselves."
                        + "\n\nA .cia does not show in the list: it is installed first. On the 3DS screen tap the menu, then Install CIA, and pick the file. When it is done the game shows in the list. An encrypted .cia or .3ds (even only its manual) needs your own 3DS's keys: your aes_keys.txt in Azahar's sysdata folder. Nintendo DS games (.nds) do not run here.";
                add = es ? "En la siguiente pantalla toca Agregar carpeta de juegos (Add games folder) y elige la carpeta donde tienes tus juegos." : "On the next screen, tap Add games folder and pick the folder with your games.";
        }
        String who = key.equals(GC) ? "Dolphin" : key.equals(WIIU) ? "Cemu" : "Azahar";
        String head = es ? who + " corre estos juegos dentro de 3decker-NX, con sus propias pantallas y ajustes." : who + " runs these games inside 3decker-NX, with its own screens and settings.";
        String own = es ? "Los juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos." : "Games must be dumps of games you own. The app neither comes with games nor downloads them.";
        return head + "\n\n" + files + "\n\n" + own + "\n\n" + add + extra;
    }

    /** Settings › Help › Files each console reads: the page of any console, again, without opening it */
    static void guide(Activity a) {
        boolean es = Lang.spanish(a);
        java.util.List<String> keys = new java.util.ArrayList<>();
        keys.add(SWITCH);
        if (S2.present()) keys.add(SWITCH2);
        if (Gc.present()) keys.add(GC);
        if (WiiU.present()) keys.add(WIIU);
        if (N3ds.present()) keys.add(N3DS);
        String[] names = new String[keys.size()];
        for (int i = 0; i < names.length; i++) names[i] = SWITCH.equals(keys.get(i)) ? "Switch 1" : title(keys.get(i), es);
        new dev.peanuts.ui.Sheet(a).setTitle(es ? "Archivos de cada consola" : "Files each console reads")
                .setItems(names, (d, w) -> new dev.peanuts.ui.Sheet(a).setTitle(names[w]).setMessage(text(keys.get(w), es))
                        .setPositiveButton("OK", null).show())
                .setNegativeButton(es ? "Cerrar" : "Close", null).show();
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
