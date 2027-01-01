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

    static final String GC = "gc", WIIU = "wiiu", N3DS = "3ds", SWITCH = "switch", SWITCH2 = "switch2", GBA = "gba", NDS = "nds", NES = "nes", SNES = "snes", SEGA = "sega", PS1 = "ps1", PSP = "psp", DC = "dc";

    static String title(String key, boolean es) {
        switch (key) {
            case SWITCH: return es ? "Agregar un juego de Switch" : "Adding a Switch game";
            case SWITCH2: return "Switch 2";
            case GC: return "GameCube / Wii";
            case WIIU: return "Wii U";
            case GBA: return "Game Boy";
            case NDS: return "Nintendo DS";
            case NES: return "NES";
            case SNES: return "Super Nintendo";
            case SEGA: return "Sega";
            case PS1: return "PlayStation";
            case PSP: return "PSP";
            case DC: return "Dreamcast";
            case SmallFiles.WS: return "WonderSwan";
            case SmallFiles.NGP: return "Neo Geo Pocket";
            case SmallFiles.LYNX: return "Atari Lynx";
            case SmallFiles.PCE: return "PC Engine";
            case SmallFiles.PS2: return "PlayStation 2";
            case SmallFiles.X360: return "Xbox 360";
            case SmallFiles.SATURN: return "Sega Saturn";
            default: return "Nintendo 3DS";
        }
    }

    /**
     * Switch 1 and Switch 2: which files a game can be, how a folder with a .nup is added, and on Switch 1 that a .nup is used as it is, so it must already hold the update the game needs (the build of a
     * .nup made without it stops at an untested version: a player's Super Mario Galaxy, base 1.0.0 in the .nup, its 1.3.1 update beside it)
     */
    static String switchText(boolean two, boolean es) {
        String head = two
                ? (es ? "Los juegos de Switch 2 corren en su propia sección de 3decker-NX, con su lista, sus ajustes y sus preparaciones." : "Switch 2 games run in their own part of 3decker-NX, with their own list, settings and builds.")
                : (es ? "3decker-NX prepara cada juego de Switch para tu teléfono la primera vez, y luego lo juega." : "3decker-NX builds each Switch game for your phone the first time, then plays it.");
        String files = es ? "Un juego puede ser un .nsp, .nsz, .xci, .xcz, un .nup o una carpeta de dump."
                : "A game can be an .nsp, .nsz, .xci or .xcz, a .nup, or a dump folder.";
        String folder = two
                ? (es ? "Una carpeta con tu .nup: toca + y elige adentro el .nup del juego. Un .nup se lee donde está, así que no lo muevas ni lo borres."
                        : "A folder with your .nup: tap + and choose the game's .nup inside it. A .nup is read where it is, so do not move or delete it.")
                : (es ? "Una carpeta con tu .nup: toca + y elige la opción de carpeta. La app agrega todos los juegos que tenga. Un .nup se lee donde está, así que no lo muevas ni lo borres."
                        : "A folder with your .nup: tap + and choose the option for a folder. The app adds every game in it. A .nup is read where it is, so do not move or delete it.");
        String update = two   // both find the update and DLC .nup files beside the game's (Nup.companions)
                ? (es ? "Actualizaciones y DLC en su propio .nup: déjalos en la misma carpeta que el .nup del juego y permite el acceso a todos los archivos, y la app los usa. Si agregas uno después, vuelve a preparar el juego. Si eliges una actualización en NSP, la app te pide el juego base."
                        : "Updates and DLC in a .nup of their own: keep them in the same folder as the game's .nup and allow All files access, and the app uses them. If you add one later, prepare the game again. If you choose an update as NSP, the app asks for the base game.")
                : es ? "Actualizaciones y DLC: pueden venir dentro del .nup del juego, o en su propio .nup en la misma carpeta; en ese caso permite el acceso a todos los archivos, y la app los une. Si agregas uno después, vuelve a preparar el juego. "
                        + "Si los tienes en NSP, usa el NSP o XCI base junto con el NSP de la actualización (y de sus DLC): la app arma un .nup nuevo con todo adentro."
                : "Updates and DLC: they can be inside the game's .nup, or in a .nup of their own in the same folder; then allow All files access, and the app joins them. If you add one later, prepare the game again. "
                        + "If you have them as NSP, use the base NSP or XCI together with the update's NSP (and its DLC): the app makes a new .nup with all of them in it.";
        String own = es ? "Los juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos." : "Games must be dumps of games you own. The app neither comes with games nor downloads them.";
        return head + "\n\n" + files + "\n\n" + folder + "\n\n" + update + "\n\n" + own;
    }

    /** 3DECKER-NX: Game Boy, Game Boy Color and Game Boy Advance: the app's own screen, so the page says where its folder and saves are */
    static String gbaText(boolean es) {
        return es ? "Los juegos de Game Boy, Game Boy Color y Game Boy Advance se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en .gb, .gbc y .gba, o uno dentro de un .zip. No hace falta BIOS; si tienes la de tu propia consola, ponla en la carpeta gba/system de la app (gba_bios.bin)."
                + "\n\nLas partidas se guardan solas en la carpeta gba/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "Game Boy, Game Boy Color and Game Boy Advance games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads .gb, .gbc and .gba games, or one inside a .zip. No BIOS is needed; if you have your own console's, put it in the app's gba/system folder (gba_bios.bin)."
                + "\n\nGames save by themselves in the app's gba/saves folder; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: Nintendo DS: the Game Boy's screen with another core; the page says where its folder, saves and optional BIOS are, and how the touch screen works */
    static String ndsText(boolean es) {
        return es ? "Los juegos de Nintendo DS se juegan en la app, con botones en pantalla o con un mando. La pantalla táctil del DS es la de abajo: tócala con el dedo."
                + "\n\nLee juegos en .nds, o uno dentro de un .zip. No hace falta BIOS; si tienes la de tu propia consola, ponla en la carpeta nds/system de la app (bios7.bin, bios9.bin y firmware.bin)."
                + "\n\nLas partidas se guardan solas en la carpeta nds/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado, intercambia las pantallas y las pone una al lado de la otra."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "Nintendo DS games play inside the app, with on-screen buttons or a controller. The DS's touch screen is the bottom one: touch it with your finger."
                + "\n\nIt reads .nds games, or one inside a .zip. No BIOS is needed; if you have your own console's, put it in the app's nds/system folder (bios7.bin, bios9.bin and firmware.bin)."
                + "\n\nGames save by themselves in the app's nds/saves folder; the game's menu (the ≡ button or Back) saves and loads a state, swaps the screens and puts them side by side."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: NES and Super Nintendo: the Game Boy's screen with their own cores; no file of the console is needed */
    static String nesText(boolean snes, boolean es) {
        String what = snes ? "Super Nintendo" : "NES", dir = snes ? "snes" : "nes", files = snes ? ".sfc, .smc, .swc" : ".nes, .unf", last = snes ? ".fig" : ".unif";
        String not = es ? (snes ? "Unos pocos cartuchos con un chip especial todavía no funcionan: la app te lo dice al abrirlos." : "Los juegos de Famicom Disk System (.fds) todavía no funcionan.")
                : (snes ? "A few cartridges with a special chip do not work yet: the app says so when you open one." : "Famicom Disk System games (.fds) do not work yet.");
        return es ? "Los juegos de " + what + " se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en " + files + " y " + last + ", o uno dentro de un .zip. No hace falta ningún archivo de la consola. " + not
                + "\n\nLas partidas se guardan solas en la carpeta " + dir + "/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : what + " games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads " + files + " and " + last + " games, or one inside a .zip. No file from the console is needed. " + not
                + "\n\nGames save by themselves in the app's " + dir + "/saves folder; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: Sega's consoles: which files each is, and that a Sega CD needs the player's own BIOS */
    static String segaText(boolean es) {
        return es ? "Los juegos de Sega Genesis (Mega Drive), Master System y Game Gear se juegan en la app, con botones en pantalla o con un mando. Los de Sega CD y 32X son experimentales: todavía no los hemos probado."
                + "\n\nLee juegos de Genesis en .md, .gen, .smd y .bin, de Master System en .sms, de Game Gear en .gg y de 32X en .32x, o uno dentro de un .zip. Los de Sega CD van en .cue con sus .bin, .chd, .iso o .m3u (varios discos), sin comprimir en .zip."
                + "\n\nLos cartuchos no necesitan ningún archivo de la consola. Sega CD necesita la BIOS de tu propia consola (bios_CD_U.bin, bios_CD_E.bin o bios_CD_J.bin, según la región del disco) y 32X la suya: la app te pide el archivo que falta y guarda una copia en su carpeta sega/system."
                + "\n\nLas partidas se guardan solas en la carpeta sega/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "Sega Genesis (Mega Drive), Master System and Game Gear games play inside the app, with on-screen buttons or a controller. Sega CD and 32X games are experimental: we have not tested them yet."
                + "\n\nIt reads Genesis games as .md, .gen, .smd and .bin, Master System as .sms, Game Gear as .gg and 32X as .32x, or one inside a .zip. Sega CD games are a .cue with its .bin files, a .chd, an .iso or an .m3u (several discs), not inside a .zip."
                + "\n\nCartridges need no file from the console. Sega CD needs your own console's BIOS (bios_CD_U.bin, bios_CD_E.bin or bios_CD_J.bin, by the disc's region) and 32X its own: the app asks for the file that is missing and keeps a copy in its sega/system folder."
                + "\n\nGames save by themselves in the app's sega/saves folder; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: PlayStation: which files a disc is, its memory card, and the optional BIOS */
    static String ps1Text(boolean es) {
        return es ? "Los juegos de PlayStation se juegan en la app, con botones y palancas en pantalla o con un mando."
                + "\n\nLee discos en .cue con sus .bin (juntos en la misma carpeta), .chd, .pbp e .iso, sin comprimir en .zip. Para un juego de varios discos, un archivo .m3u con el nombre de cada disco en una línea: el menú del juego los cambia."
                + "\n\nNo hace falta BIOS. Si un juego no arranca o falla, usa la de tu propia consola: en el menú del juego, Usar la BIOS de mi consola."
                + "\n\nCada juego tiene su propia tarjeta de memoria, en la carpeta ps1/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "PlayStation games play inside the app, with on-screen buttons and sticks or a controller."
                + "\n\nIt reads discs as a .cue with its .bin files (together in the same folder), .chd, .pbp and .iso, not inside a .zip. For a game of several discs, an .m3u file with each disc's name on a line: the game's menu changes them."
                + "\n\nNo BIOS is needed. If a game does not start or fails, use your own console's: in the game's menu, Use my console's BIOS."
                + "\n\nEach game has its own memory card, in the app's ps1/saves folder; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: PSP: that it is a test, which files, its memory stick, and that nothing of the console is needed */
    static String pspText(boolean es) {
        return es ? "Los juegos de PSP se juegan en la app, con botones y palanca en pantalla o con un mando. Son experimentales: en nuestro teléfono solo hemos abierto dos juegos caseros gratuitos. Todavía no hemos probado ningún otro."
                + "\n\nLee juegos en .iso, .cso, .chd y .pbp, sin comprimir en .zip. Un juego de PlayStation en .pbp va en la carpeta de PlayStation."
                + "\n\nNo hace falta BIOS ni ningún archivo de la consola."
                + "\n\nLos juegos guardan solos en la carpeta psp/saves de la app, como en la tarjeta de la consola; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nSi un juego va lento, prueba Saltar cuadros en su menú. El juego en línea y entre consolas no está."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "PSP games play inside the app, with on-screen buttons and a stick or a controller. They are experimental: on our phone we have run only two free homemade games. We have not tested any other game yet."
                + "\n\nIt reads games as .iso, .cso, .chd and .pbp, not inside a .zip. A PlayStation game in a .pbp goes in PlayStation's folder."
                + "\n\nNo BIOS and no file from the console is needed."
                + "\n\nGames save by themselves in the app's psp/saves folder, as on the console's memory stick; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nIf a game runs slowly, try Frame skip in its menu. Online and console-to-console play are not there."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    /** 3DECKER-NX: Dreamcast: that it is a test, which files and that a disc's go together, its memory card, and that nothing of the console is needed */
    static String dcText(boolean es) {
        return es ? "Los juegos de Dreamcast se juegan en la app, con botones y palanca en pantalla o con un mando. Son experimentales: en nuestro teléfono solo hemos abierto dos discos de prueba hechos por nosotros, y los dos muestran imagen. Todavía no hemos probado ningún otro juego."
                + "\n\nLee discos en .gdi o .cue con sus pistas (todas juntas en la misma carpeta), .chd y .cdi, sin comprimir en .zip. Para un juego de varios discos, un archivo .m3u con el nombre de cada disco en una línea: el menú del juego los cambia."
                + "\n\nNo hace falta BIOS ni ningún archivo de la consola."
                + "\n\nLos juegos guardan solos en su tarjeta de memoria (VMU), en la carpeta dc/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                + "\n\nSi un juego va lento, prueba Saltar cuadros en su menú. El juego en línea no está."
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : "Dreamcast games play inside the app, with on-screen buttons and a stick or a controller. They are experimental: on our phone we have opened only two test discs of our own, and both show a picture. We have not tested any other game yet."
                + "\n\nIt reads discs as a .gdi or .cue with its tracks (all together in the same folder), .chd and .cdi, not inside a .zip. For a game of several discs, an .m3u file with each disc's name on a line: the game's menu changes them."
                + "\n\nNo BIOS and no file from the console is needed."
                + "\n\nGames save by themselves on their memory card (VMU), in the app's dc/saves folder; the game's menu (the ≡ button or Back) saves and loads a state."
                + "\n\nIf a game runs slowly, try Frame skip in its menu. Online play is not there."
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.";
    }

    private static final String UNTESTED = "This is new: we have not tested it on a phone yet.", UNTESTED_ES = "Es nuevo: todavía no lo hemos probado en un teléfono.";

    /** What a phone showed of a console of new_consoles.tsv; null for any other. One that is shown says what was seen, not UNTESTED (dm/tools/tests/test_android_new_consoles.py) */
    static String onPhone(String key, boolean es) {
        // PlayStation 2
        if (SmallFiles.PS2.equals(key)) return es ? UNTESTED_ES : UNTESTED;
        // Sega Saturn
        if (SmallFiles.SATURN.equals(key)) return es ? UNTESTED_ES : UNTESTED;
        // Xbox 360
        if (SmallFiles.X360.equals(key)) return es ? UNTESTED_ES : UNTESTED;
        return null;
    }

    /** 3DECKER-NX: the small consoles (android/smalllib): which files, the buttons where they need words, and where the saves are */
    static String smallText(String key, boolean es) {
        String play = "";
        if (SmallFiles.WS.equals(key)) play = es ? "Los juegos de WonderSwan y WonderSwan Color se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en .ws y .wsc, o uno dentro de un .zip. No hace falta BIOS."
                + "\n\nLos juegos que se juegan con la consola de pie se muestran así solos, y la consola tiene dos crucetas: con un mando, la segunda es la palanca derecha. Si la imagen sale de lado, toca Girar la imagen en el menú del juego."
                : "WonderSwan and WonderSwan Color games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads games as .ws and .wsc, or one inside a .zip. No BIOS is needed."
                + "\n\nGames played with the console held upright show that way by themselves, and the console has two crosses: on a controller, the second one is the right stick. If the picture lies on its side, tap Turn the picture in the game's menu.";
        else if (SmallFiles.NGP.equals(key)) play = es ? "Los juegos de Neo Geo Pocket y Neo Geo Pocket Color se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en .ngp y .ngc, o uno dentro de un .zip. No hace falta BIOS."
                + "\n\nEl botón Option de la consola es Start (+)."
                : "Neo Geo Pocket and Neo Geo Pocket Color games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads games as .ngp and .ngc, or one inside a .zip. No BIOS is needed."
                + "\n\nThe console's Option button is Start (+).";
        else if (SmallFiles.LYNX.equals(key)) play = es ? "Los juegos de Atari Lynx se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en .lnx y .lyx, o uno dentro de un .zip. No hace falta BIOS."
                + "\n\nLos botones Option 1 y Option 2 de la consola son L y R, y Pause es Start (+). Algunos juegos se juegan con la consola de pie: si la imagen sale de lado, toca Girar la imagen en el menú del juego."
                : "Atari Lynx games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads games as .lnx and .lyx, or one inside a .zip. No BIOS is needed."
                + "\n\nThe console's Option 1 and Option 2 buttons are L and R, and Pause is Start (+). Some games are played with the console held upright: if the picture lies on its side, tap Turn the picture in the game's menu.";
        else if (SmallFiles.PCE.equals(key)) play = es ? "Los juegos de PC Engine y TurboGrafx-16 se juegan en la app, con botones en pantalla o con un mando."
                + "\n\nLee juegos en .pce, o uno dentro de un .zip. No hace falta BIOS."
                + "\n\nSolo juegos en cartucho (HuCard): los de CD no se abren. El botón I de la consola es A, II es B y Run es Start (+). Para un juego hecho para el mando de seis botones, toca Seis botones en su menú."
                : "PC Engine and TurboGrafx-16 games play inside the app, with on-screen buttons or a controller."
                + "\n\nIt reads games as .pce, or one inside a .zip. No BIOS is needed."
                + "\n\nOnly cartridge games (HuCard): CD games do not open. The console's I button is A, II is B and Run is Start (+). For a game made for the six-button controller, tap Six buttons in its menu.";
        else if (SmallFiles.SATURN.equals(key)) play = es ? "Los juegos de Sega Saturn se juegan en la app, con botones en pantalla o con un mando. Es experimental."
                + "\n\nLee discos en .cue con sus pistas, .chd e .iso."
                + "\n\nNecesita la BIOS de tu propia Saturn: la app te la pide al abrir el primer juego y guarda una copia. La app no la trae ni la descarga."
                + "\n\nCon un mando, A, B y C son los botones izquierdo, de abajo y derecho; X, Y y Z son L1, el de arriba y R1; L y R son L2 y R2."
                : "Sega Saturn games play inside the app, with on-screen buttons or a controller. This is experimental."
                + "\n\nIt reads discs as .cue with their tracks, .chd and .iso."
                + "\n\nIt needs your own Saturn's BIOS: the app asks for it when you open the first game and keeps a copy. The app neither comes with it nor downloads it."
                + "\n\nOn a controller, A, B and C are the left, lower and right face buttons; X, Y and Z are L1, the upper one and R1; L and R are L2 and R2.";
        else if (SmallFiles.X360.equals(key)) play = es ? "Los juegos de Xbox 360 se juegan en la app, con botones en pantalla o con un mando. Es un experimento: muchos juegos no arrancan o van lentos, y solo se ofrece en los teléfonos más potentes."
                + "\n\nLee juegos en .iso y .zar, y un .xex con su carpeta. No hace falta ningún archivo de la consola."
                + "\n\nNo hay estados: se guarda desde el propio juego, en la carpeta x360/system/Xenia-Edge/content. Si se ve mal, prueba un driver de GPU Turnip."
                : "Xbox 360 games play inside the app, with on-screen buttons or a controller. It is an experiment: many games do not start or are slow, and only the strongest phones are offered it."
                + "\n\nIt reads games as .iso and .zar, and a .xex with its folder. No file from the console is needed."
                + "\n\nThere are no save states: save inside the game, in the x360/system/Xenia-Edge/content folder. If the picture is wrong, try a Turnip GPU driver.";
        else if (SmallFiles.PS2.equals(key)) play = es ? "Los juegos de PlayStation 2 se juegan en la app, con botones en pantalla o con un mando. Es experimental y pide un teléfono potente."
                + "\n\nLee juegos en .iso, .chd, .cso y .zso, y .m3u para los de varios discos."
                + "\n\nNecesita la BIOS de tu propia PlayStation 2: la app te la pide al abrir el primer juego y guarda una copia. La app no la trae ni la descarga. La memory card está en la carpeta ps2/system/pcsx2/memcards."
                : "PlayStation 2 games play inside the app, with on-screen buttons or a controller. It is experimental and asks for a strong phone."
                + "\n\nIt reads games as .iso, .chd, .cso and .zso, and .m3u for those of several discs."
                + "\n\nIt needs your own PlayStation 2's BIOS: the app asks for it when you open the first game and keeps a copy. The app neither comes with it nor downloads it. The memory card is in the ps2/system/pcsx2/memcards folder.";
        String saves = SmallFiles.X360.equals(key) ? "" : SmallFiles.PS2.equals(key) ? es ? "\n\nEl menú del juego (el botón ≡ o Atrás) guarda y carga un estado." : "\n\nThe game's menu (the ≡ button or Back) saves and loads a state."
                : SmallFiles.SATURN.equals(key) ? es ? "\n\nLas partidas se guardan solas en la carpeta saturn/saves de la app. En esta consola no hay estados: guarda dentro del juego." : "\n\nGames save by themselves in the app's saturn/saves folder. This console has no save states: save inside the game."
                : es ? "\n\nLas partidas se guardan solas en la carpeta " + key + "/saves de la app; el menú del juego (el botón ≡ o Atrás) guarda y carga un estado."
                : "\n\nGames save by themselves in the app's " + key + "/saves folder; the game's menu (the ≡ button or Back) saves and loads a state.";
        boolean own = onPhone(key, es) != null;   // said after the rest (shown)
        return play + saves + (es ? (own ? "" : "\n\nEs nuevo: todavía no lo hemos probado en un teléfono.")
                + "\n\nLos juegos tienen que ser copias (dumps) de juegos que tú tienes. La app no trae ni descarga juegos."
                + "\n\nEn la siguiente pantalla toca Agregar carpeta de juegos y elige la carpeta donde tienes tus juegos."
                : (own ? "" : "\n\nThis is new: we have not tested it on a phone yet.")
                + "\n\nGames must be dumps of games you own. The app neither comes with games nor downloads them."
                + "\n\nOn the next screen, tap Add games folder and pick the folder with your games.");
    }

    /** The page's words (pure, for the JVM test) */
    static String text(String key, boolean es) {
        if (SWITCH.equals(key) || SWITCH2.equals(key)) return switchText(SWITCH2.equals(key), es);
        if (GBA.equals(key)) return gbaText(es);
        if (NDS.equals(key)) return ndsText(es);
        if (SEGA.equals(key)) return segaText(es);
        if (PS1.equals(key)) return ps1Text(es);
        if (PSP.equals(key)) return pspText(es);
        if (DC.equals(key)) return dcText(es);
        if (SmallFiles.WS.equals(key) || SmallFiles.NGP.equals(key) || SmallFiles.LYNX.equals(key) || SmallFiles.PCE.equals(key) || SmallFiles.PS2.equals(key) || SmallFiles.SATURN.equals(key) || SmallFiles.X360.equals(key)) return smallText(key, es);
        if (NES.equals(key) || SNES.equals(key)) return nesText(SNES.equals(key), es);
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
                        + "\n\nPara agregar juegos toca Añadir juegos, abajo a la derecha: instala un .cia, o elige tu carpeta de juegos (un .3ds, .cci o .cia ahí aparece en la lista sin instalarlo). Un .cia o .3ds cifrado (aunque sea solo su manual) necesita las claves de tu propia 3DS: tu aes_keys.txt en la carpeta sysdata de Azahar. Los juegos de Nintendo DS (.nds) no corren aquí."
                        : "It reads decrypted .3ds, .cci and .cxi games and .3dsx homebrew: those show in the folder's list by themselves."
                        + "\n\nTo add games tap Add games, at the bottom right: install a .cia, or choose your games folder (a .3ds, .cci or .cia there shows in the list without installing it). An encrypted .cia or .3ds (even only its manual) needs your own 3DS's keys: your aes_keys.txt in Azahar's sysdata folder. Nintendo DS games (.nds) do not run here.";
                add = es ? "En la siguiente pantalla toca Agregar carpeta de juegos (Add games folder) y elige la carpeta donde tienes tus juegos." : "On the next screen, tap Add games folder and pick the folder with your games.";
        }
        String head = es ? "Estos juegos corren en su propia sección de 3decker-NX, con sus propias pantallas y ajustes." : "These games run in their own part of 3decker-NX, with their own screens and settings.";   // 3DECKER-NX: by the console, not the other project's name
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
        if (Gba.present()) keys.add(GBA);
        if (Nds.present()) keys.add(NDS);
        if (Nes.present()) keys.add(NES);
        if (Snes.present()) keys.add(SNES);
        if (Sega.present()) keys.add(SEGA);
        if (Ps1.present()) keys.add(PS1);
        if (Psp.present()) keys.add(PSP);
        if (Dc.present()) keys.add(DC);
        for (Small.Console s : Small.all()) keys.add(s.key);
        String[] names = new String[keys.size()];
        for (int i = 0; i < names.length; i++) names[i] = SWITCH.equals(keys.get(i)) ? "Switch 1" : title(keys.get(i), es);
        new dev.peanuts.ui.Sheet(a).setTitle(es ? "Archivos de cada consola" : "Files each console reads")
                .setItems(names, (d, w) -> new dev.peanuts.ui.Sheet(a).setTitle(names[w]).setMessage(shown(a, keys.get(w)))
                        .setPositiveButton("OK", null).show())
                .setNegativeButton(es ? "Cerrar" : "Close", null).show();
    }

    /** A console's page in the app's language. Asked for here: Lang leaves a text over 600 characters on the screen as it is, and most of these are longer */
    static String shown(android.content.Context c, String key) {
        boolean es = Lang.spanish(c);
        String t = es ? text(key, true) : Lang.any(c, text(key, false)), phone = onPhone(key, es);
        return phone == null ? t : t + "\n\n" + (es ? phone : Lang.any(c, phone));
    }

    private static String pref(String key) { return "console_intro_" + key; }

    /** Home's console button: the page the first time, else the emulator at once */
    static void open(Activity a, String key, Runnable go) {
        if (Prefs.of(a).getBoolean(pref(key), false)) { go.run(); return; }
        boolean es = Lang.spanish(a);
        new dev.peanuts.ui.Sheet(a).setTitle(title(key, es)).setMessage(shown(a, key))
                .setPositiveButton(es ? "Continuar" : "Continue", (d, w) -> { Prefs.of(a).edit().putBoolean(pref(key), true).apply(); go.run(); })
                .setNegativeButton(es ? "Ahora no" : "Not now", null)
                .show();
    }
}
