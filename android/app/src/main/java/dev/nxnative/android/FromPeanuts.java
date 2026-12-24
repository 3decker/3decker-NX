package dev.nxnative.android;

/**
 * 3DECKER-NX: Settings › Help › I come from Peanuts: how a player of Peanuts Native brings the Switch games, packs and saves they have. Every text of the
 * guide is in {@link #STEPS}, in its three languages, so a correction is one line here. Checked against the code (test_from_peanuts.py): Export pack… and
 * Import pack… are under Files on a game's page (GameAreas, GameSheet.filesArea before the first Prepare), a pack is checked by dev.peanuts.pack.PackImport,
 * and Back up saves writes save-backups/&lt;title ID&gt;, which Import save › A save folder reads (SaveZip.backups).
 */
final class FromPeanuts {
    private FromPeanuts() {}

    /** Each step: its heading, then what to do; en, es, pt */
    static final String[][][] STEPS = {
            {{"1. Add the folder of your games", "1. Agrega la carpeta de tus juegos", "1. Adicione a pasta dos seus jogos"},
             {"Your .nup files work as they are. Tap Add folder below and pick the folder they are in: there is nothing to copy.",
              "Tus archivos .nup sirven como están. Toca Agregar carpeta aquí abajo y elige la carpeta donde están: no hay que copiar nada.",
              "Seus arquivos .nup servem como estão. Toque em Adicionar pasta aqui embaixo e escolha a pasta deles: não é preciso copiar nada."}},
            {{"2. Bring the prepared game", "2. Trae el juego preparado", "2. Traga o jogo preparado"},
             {"Each app keeps its own prepared pack. In Peanuts: the game's page › Files › Export pack…. Then here, before you tap Prepare: the game's page › Files › Import pack…, and pick that .zip.",
              "Cada app guarda su propio paquete preparado. En Peanuts: página del juego › Files › Export pack…. Después aquí, antes de tocar Preparar: página del juego › Archivos › Importar paquete…, y elige ese .zip.",
              "Cada app guarda o seu próprio pack preparado. No Peanuts: página do jogo › Files › Export pack…. Depois aqui, antes de tocar em Preparar: página do jogo › Arquivos › Importar pack…, e escolha esse .zip."},
             {"It has to be the same game and the same version. If the app does not accept the pack, nothing changes: tap Prepare. Sometimes Prepare is still needed after the import, but it does less.",
              "Tiene que ser el mismo juego y la misma versión. Si la app no acepta el paquete, no cambia nada: toca Preparar. A veces hace falta Preparar después de importar, pero hace menos trabajo.",
              "Tem que ser o mesmo jogo e a mesma versão. Se o app não aceitar o pack, nada muda: toque em Preparar. Às vezes ainda é preciso Preparar depois de importar, mas dá menos trabalho."}},
            {{"3. Bring your save", "3. Trae tu partida", "3. Traga o seu salvamento"},
             {"Saves go apart from the pack. In Peanuts: the game's page › Saves › Back up saves. Here, once the game is ready to play: the game's page › Saves › Import save › A save folder, and pick the folder with the game's code inside save-backups (or the .zip, if Peanuts made one).",
              "Las partidas van aparte del paquete. En Peanuts: página del juego › Saves › Back up saves. Aquí, cuando el juego ya esté listo para jugar: página del juego › Partidas › Importar partida › Una carpeta de partida, y elige la carpeta con el código del juego dentro de save-backups (o el .zip, si Peanuts hizo uno).",
              "Os salvamentos vão separados do pack. No Peanuts: página do jogo › Saves › Back up saves. Aqui, quando o jogo já estiver pronto para jogar: página do jogo › Salvamentos › Importar salvamento › Uma pasta de salvamento, e escolha a pasta com o código do jogo dentro de save-backups (ou o .zip, se o Peanuts criou um)."}},
            {{"Before you start", "Antes de empezar", "Antes de começar"},
             {"This is for Switch 1 games. Start with a small game and check your free space: the .zip and the new copy each take as much as the pack. Delete nothing in Peanuts until the game works here.",
              "Esto es para juegos de Switch 1. Empieza con un juego pequeño y revisa el espacio libre: el .zip y la copia nueva ocupan cada uno lo mismo que el paquete. No borres nada en Peanuts hasta que el juego funcione aquí.",
              "Isto é para jogos de Switch 1. Comece com um jogo pequeno e confira o espaço livre: o .zip e a nova cópia ocupam, cada um, o mesmo que o pack. Não apague nada no Peanuts até o jogo funcionar aqui."}},
    };

    static void show(MainActivity a) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        for (String[][] step : STEPS) {
            box.group(dev.peanuts.ui.Sheet.heading(a, say(a, step[0])));
            for (int i = 1; i < step.length; i++) box.note(say(a, step[i]));
        }
        new dev.peanuts.ui.Sheet(a).setTitle("I come from Peanuts").setView(box)
                .setPositiveButton("Got it", null)
                .setNeutralButton("Add folder", (d, w) -> dev.peanuts.ui.LibraryFolders.openAddSheet(a))
                .show();
    }

    private static String say(MainActivity a, String[] words) { return dev.peanuts.ui.Lang.pick(a, words[0], words[1], words[2]); }
}
