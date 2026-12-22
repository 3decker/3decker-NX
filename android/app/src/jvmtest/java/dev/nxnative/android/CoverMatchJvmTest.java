package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;

/** 3DECKER-NX: CoverMatch (a Game Boy, DS or N64 file's box among libretro-thumbnails' names, a ROM header's title, GitHub's tree answer) on a plain JVM */
public final class CoverMatchJvmTest {
    private static void eq(Object want, Object got) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got);
    }

    // real names from libretro-thumbnails' Named_Boxarts (2026-12), with their look-alikes
    static final List<String> N64 = Arrays.asList(
            "Paper Mario (Europe) (En,Fr,De,Es).png", "Paper Mario (USA).png", "Super Mario 64 (Japan).png", "Super Mario 64 (USA).png", "Super Mario 64 (Europe) (En,Fr,De).png",
            "Legend of Zelda, The - Ocarina of Time (Europe) (En,Fr,De).png", "Legend of Zelda, The - Ocarina of Time (USA).png", "Legend of Zelda, The - Ocarina of Time (USA) (Rev 2).png",
            "Mario Kart 64 (USA).png", "Mario Kart 64 (Japan).png", "Banjo-Kazooie (USA).png", "Super Smash Bros. (USA).png", "Conker's Bad Fur Day (USA).png",
            "Donkey Kong 64 (USA).png", "Donkey Kong 64 (USA) (Kiosk Demo).png", "Mario Party 2 (USA).png", "Mario Party 3 (USA).png");
    static final List<String> NDS = Arrays.asList(
            "Super Mario 64 DS (Europe) (En,Fr,De,Es,It).png", "Super Mario 64 DS (Japan) (Rev 1).png", "Super Mario 64 DS (Japan).png", "Super Mario 64 DS (Korea).png",
            "Super Mario 64 DS (USA) (Demo) (Kiosk).png", "Super Mario 64 DS (USA, Australia) (Rev 1).png", "Super Mario 64 DS (USA).png",
            "Legend of Zelda, The - Spirit Tracks (Europe) (En,Fr,De,Es,It).png", "Legend of Zelda, The - Spirit Tracks (USA) (DPAD).png",
            "Legend of Zelda, The - Spirit Tracks (USA) (En,Fr,Es) (Demo) (Kiosk).png", "Legend of Zelda, The - Spirit Tracks (USA) (En,Fr,Es).png",
            "Pokemon - Platinum Version (USA).png", "Pokemon - Platinum Version (Europe) (Rev 10).png", "Pokemon - HeartGold Version (USA).png",
            "Pokemon Mystery Dungeon - Explorers of Sky (USA).png", "Pokemon Mystery Dungeon - Explorers of Time (USA).png", "Mario Kart DS (USA, Australia) (En,Fr,De,Es,It).png");
    static final List<String> GBA = Arrays.asList(
            "Pokemon - Emerald Version (USA, Europe).png", "Pokemon - Emerald Version (USA, Europe) (Alternate).png", "Pokemon - Pocket Monsters Emerald (Japan).png",
            "Pokemon - FireRed Version (USA, Europe).png", "Legend of Zelda, The - The Minish Cap (USA).png", "Metroid Fusion (USA).png", "Kirby _ The Amazing Mirror (USA).png",
            "Mario Kart - Super Circuit (USA).png", "Golden Sun - The Lost Age (USA, Europe).png", "Urbz, The - Sims in the City (USA, Europe).png");
    static final List<String> GB = Arrays.asList(
            "Super Mario Land 2 - 6 Golden Coins (USA, Europe).png", "Super Mario Land 2 - 6-tsu no Kinka (Japan).png", "Pokemon - Red Version (USA, Europe) (SGB Enhanced).png",
            "Tetris (World) (Rev 1).png", "Tetris (Japan) (En).png");
    static final List<String> GBC = Arrays.asList("Pokemon - Crystal Version (USA).png", "Legend of Zelda, The - Oracle of Seasons (USA, Australia).png");

    public static void main(String[] args) {
        // the plain title
        eq("legend of zelda spirit tracks", CoverMatch.norm("Legend of Zelda, The - Spirit Tracks (USA) (En,Fr,Es).png"));
        eq("legend of zelda spirit tracks", CoverMatch.norm("The Legend of Zelda - Spirit Tracks.nds"));
        eq("super mario 64 ds", CoverMatch.norm("Super Mario 64 DS (USA, Australia) (Rev 1)"));
        eq("pokemon emerald", CoverMatch.norm("pokemon_emerald.gba"));
        eq("pokemon emerald", CoverMatch.norm("Pokemon - Emerald Version (USA, Europe)"));
        eq("pokemon black 2", CoverMatch.norm("Pokémon - Black Version 2.nds"));
        eq("conkers bad fur day", CoverMatch.norm("Conker's Bad Fur Day [!].z64"));
        eq("final fantasy 6 advance", CoverMatch.norm("Final Fantasy VI Advance.gba"));
        eq("dr mario", CoverMatch.norm("Dr. Mario"));
        eq("", CoverMatch.norm("(USA).gba"));

        CoverMatch.Index n64 = new CoverMatch.Index(N64), nds = new CoverMatch.Index(NDS), gba = new CoverMatch.Index(GBA), gb = new CoverMatch.Index(GB), gbc = new CoverMatch.Index(GBC);
        // N64: "64" dropped only when the name does not match with it
        eq("Paper Mario (USA)", CoverMatch.best(n64, "Paper Mario 64.z64", "N64"));
        eq("Super Mario 64 (USA)", CoverMatch.best(n64, "Super Mario 64.z64", "N64"));
        eq("Mario Kart 64 (USA)", CoverMatch.best(n64, "mario_kart_64.n64", "N64"));
        eq("Legend of Zelda, The - Ocarina of Time (USA)", CoverMatch.best(n64, "zelda ocarina of time.z64", "N64"));
        eq("Legend of Zelda, The - Ocarina of Time (USA)", CoverMatch.best(n64, "The Legend of Zelda - Ocarina of Time.v64", "N64"));
        eq("Conker's Bad Fur Day (USA)", CoverMatch.best(n64, "Conkers Bad Fur Day.z64", "N64"));
        eq("Donkey Kong 64 (USA)", CoverMatch.best(n64, "Donkey Kong 64.z64", "N64"));   // not its kiosk demo
        eq("Super Smash Bros. (USA)", CoverMatch.best(n64, "Super Smash Bros.z64", "N64"));
        eq("Mario Party 2 (USA)", CoverMatch.best(n64, "Mario Party 2.z64", "N64"));
        eq(null, CoverMatch.best(n64, "Mario Party.z64", "N64"));   // 2 or 3: not sure
        // DS: the USA box without extra tags, never the demo
        eq("Super Mario 64 DS (USA)", CoverMatch.best(nds, "Super Mario 64 DS.nds", "NDS"));
        eq("Legend of Zelda, The - Spirit Tracks (USA) (En,Fr,Es)", CoverMatch.best(nds, "The Legend of Zelda - Spirit Tracks.nds", "NDS"));
        eq("Pokemon - Platinum Version (USA)", CoverMatch.best(nds, "Pokemon Platinum.nds", "NDS"));
        eq("Pokemon - HeartGold Version (USA)", CoverMatch.best(nds, "pokemon_heartgold.nds", "NDS"));
        eq(null, CoverMatch.best(nds, "Pokemon Mystery Dungeon.nds", "NDS"));   // Sky or Time
        // GBA
        eq("Pokemon - Emerald Version (USA, Europe)", CoverMatch.best(gba, "pokemon_emerald.gba", "GBA"));
        eq("Pokemon - FireRed Version (USA, Europe)", CoverMatch.best(gba, "Pokemon Fire Red.gba", "GBA"));
        eq("Legend of Zelda, The - The Minish Cap (USA)", CoverMatch.best(gba, "The Legend of Zelda - The Minish Cap.gba", "GBA"));
        eq("Kirby _ The Amazing Mirror (USA)", CoverMatch.best(gba, "Kirby & The Amazing Mirror.gba", "GBA"));
        eq("Mario Kart - Super Circuit (USA)", CoverMatch.best(gba, "Mario Kart Super Circuit.gba", "GBA"));
        // GB: a subtitle left out finds the one western title
        eq("Super Mario Land 2 - 6 Golden Coins (USA, Europe)", CoverMatch.best(gb, "Super Mario Land 2.gb", "GB"));
        eq("Tetris (World) (Rev 1)", CoverMatch.best(gb, "Tetris.gb", "GB"));
        eq("Pokemon - Red Version (USA, Europe) (SGB Enhanced)", CoverMatch.best(gb, "Pokemon Red.gb", "GB"));
        eq("Pokemon - Crystal Version (USA)", CoverMatch.best(gbc, "Pokemon Crystal.gbc", "GBC"));
        // nothing for homebrew and random names
        for (CoverMatch.Index ix : new CoverMatch.Index[] {n64, nds, gba, gb, gbc}) {
            for (String f : new String[] {"ucity.gb", "ucity.gbc", "game.gba", "rom1.nds", "test.z64", "my game.nds", "homebrew test rom.gba", "1234.n64", "zelda.gb", "(USA).gba", ""}) {
                eq(null, CoverMatch.best(ix, f, "N64"));
                eq(null, CoverMatch.best(ix, f, "GBA"));
            }
        }
        eq(null, CoverMatch.best(gba, "Golden Sun 2.gba", "GBA"));   // a sequel's number is not its subtitle
        eq(null, CoverMatch.best(gba, "Sims.gba", "GBA"));
        eq(null, CoverMatch.best(null, "Paper Mario.z64", "N64"));

        // ranking: no demo, USA before World, Europe, Japan; extra tags last
        eq(true, CoverMatch.rank("X (USA)") < CoverMatch.rank("X (World)"));
        eq(true, CoverMatch.rank("X (World)") < CoverMatch.rank("X (Europe)"));
        eq(true, CoverMatch.rank("X (Europe)") < CoverMatch.rank("X (Japan)"));
        eq(true, CoverMatch.rank("X (Japan)") < CoverMatch.rank("X (USA) (Beta)"));
        eq(true, CoverMatch.rank("X (USA) (Rev 1)") < CoverMatch.rank("X (USA) (Proto)"));
        eq(true, CoverMatch.rank("X (USA) (En,Fr,Es)") < CoverMatch.rank("X (USA) (DPAD)"));

        // header titles
        byte[] nds2 = new byte[CoverMatch.HEADER];
        put(nds2, 0, "SUPERMARIO64"); put(nds2, 0x0C, "ASME");
        eq("SUPERMARIO64", CoverMatch.headerTitle("NDS", nds2));
        eq(true, CoverMatch.cut("NDS", "SUPERMARIO64"));
        eq("Super Mario 64 DS (USA)", CoverMatch.byTitle(nds, "SUPERMARIO64", true));
        byte[] gbaH = new byte[CoverMatch.HEADER];
        put(gbaH, 0xA0, "POKEMON EMER"); gbaH[0xB2] = (byte) 0x96;
        eq("POKEMON EMER", CoverMatch.headerTitle("GBA", gbaH));
        eq("Pokemon - Emerald Version (USA, Europe)", CoverMatch.byTitle(gba, "POKEMON EMER", true));
        gbaH[0xB2] = 0;
        eq(null, CoverMatch.headerTitle("GBA", gbaH));   // not a GBA header
        byte[] z64 = new byte[CoverMatch.HEADER];
        z64[0] = (byte) 0x80; z64[1] = 0x37; z64[2] = 0x12; z64[3] = 0x40;
        put(z64, 0x20, "PAPER MARIO         ");
        eq("PAPER MARIO", CoverMatch.headerTitle("N64", z64));
        eq(false, CoverMatch.cut("N64", "PAPER MARIO"));
        eq("Paper Mario (USA)", CoverMatch.byTitle(n64, "PAPER MARIO", false));
        byte[] v64 = new byte[CoverMatch.HEADER];
        for (int i = 0; i < 0x40; i++) v64[i] = z64[i ^ 1];
        eq("PAPER MARIO", CoverMatch.headerTitle("N64", v64));
        byte[] n64le = new byte[CoverMatch.HEADER];
        for (int i = 0; i < 0x40; i++) n64le[i] = z64[i ^ 3];
        eq("PAPER MARIO", CoverMatch.headerTitle("N64", n64le));
        byte[] gbH = new byte[CoverMatch.HEADER];
        gbH[0x104] = (byte) 0xCE; gbH[0x105] = (byte) 0xED;
        put(gbH, 0x134, "TETRIS");
        eq("TETRIS", CoverMatch.headerTitle("GB", gbH));
        eq("Tetris (World) (Rev 1)", CoverMatch.byTitle(gb, "TETRIS", false));
        eq(null, CoverMatch.byTitle(nds, "POKEMON MYST", true));   // the start of two titles
        eq(null, CoverMatch.byTitle(nds, "MKD", false));   // too short to tell
        eq(null, CoverMatch.headerTitle("N64", new byte[CoverMatch.HEADER]));

        // GitHub's tree answer
        String root = "{\"sha\":\"abc\",\"url\":\"x\",\"tree\":[{\"path\":\"Named_Boxarts\",\"mode\":\"040000\",\"type\":\"tree\",\"sha\":\"0123abcd\",\"url\":\"u\"},"
                + "{\"path\":\"Named_Snaps\",\"mode\":\"040000\",\"type\":\"tree\",\"sha\":\"ffff\",\"url\":\"u\"}],\"truncated\":false}";
        eq("0123abcd", CoverMatch.treeSha(root, "Named_Boxarts"));
        eq(null, CoverMatch.treeSha(root, "Named_Titles"));
        eq(false, CoverMatch.truncated(root));
        String tree = "{\"sha\":\"0123abcd\",\"tree\":[{\"path\":\"Paper Mario (USA).png\",\"mode\":\"100644\",\"type\":\"blob\",\"sha\":\"aa\",\"size\":1,\"url\":\"u\"},"
                + "{\"path\":\"Paper Mario (USA) (Beta).png\",\"mode\":\"120000\",\"type\":\"blob\",\"sha\":\"bb\",\"size\":39,\"url\":\"u\"},"
                + "{\"path\":\"Pok\\u00e9mon \\\"Q\\\" (USA).png\",\"mode\":\"100644\",\"type\":\"blob\",\"sha\":\"cc\",\"size\":1,\"url\":\"u\"},"
                + "{\"path\":\"readme.txt\",\"mode\":\"100644\",\"type\":\"blob\",\"sha\":\"dd\",\"size\":1,\"url\":\"u\"}],\"truncated\": true}";
        eq(Arrays.asList("Paper Mario (USA)", "Pok\u00e9mon \"Q\" (USA)"), CoverMatch.treePngs(tree));
        eq(true, CoverMatch.truncated(tree));
        System.out.println("ok");
    }

    private static void put(byte[] b, int at, String s) {
        byte[] t = s.getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(t, 0, b, at, t.length);
    }
}
