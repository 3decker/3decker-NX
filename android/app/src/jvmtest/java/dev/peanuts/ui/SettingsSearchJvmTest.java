// PEANUTS: SettingsSearch on the JVM (peanuts/tests/test_settings_search.py); prints "ok <n>" or throws
package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class SettingsSearchJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static final List<String> TITLES = new ArrayList<>(), TEXTS = new ArrayList<>();

    /** Every row of the sections in their order, with the value a fresh install shows */
    private static void table() {
        for (SettingsSections.Section s : SettingsSections.ALL)
            for (SettingsSections.Group g : s.groups)
                for (SettingsSections.Row r : g.rows) {
                    SettingsHelp.Help h = SettingsHelp.of(r.title);
                    TITLES.add(r.title);
                    TEXTS.add(SettingsSearch.text(r.title, s.label, g.label, h == null ? null : h.deflt));
                }
    }

    private static List<String> find(String q) {
        List<String> out = new ArrayList<>();
        for (int i : SettingsSearch.find(TITLES, TEXTS, q)) out.add(TITLES.get(i));
        return out;
    }

    public static void main(String[] a) {
        // Advanced's rule: every word, anywhere in the text, case and spaces do not matter
        eq("[]", Arrays.toString(SettingsSearch.words("   ")));
        eq("[fsr, sharp]", Arrays.toString(SettingsSearch.words("  FSR   Sharp ")));
        eq(true, SettingsSearch.matches("FSR sharpness, how strongly", SettingsSearch.words("sharp fsr")));
        eq(false, SettingsSearch.matches("FSR sharpness", SettingsSearch.words("fsr blur")));
        eq(true, SettingsSearch.matches(null, new String[0]));

        // 3DECKER-NX: Home's Find, with and without accents on either side
        for (String typed : new String[] {"pokemon", "POKÉMON", "okémon", "poke\u0301mon"}) eq(true, SettingsSearch.finds("Pokémon Violet", typed));
        eq(true, SettingsSearch.finds("Ori", "")); eq(false, SettingsSearch.finds("Pokémon Violet", "pikmin")); eq(true, SettingsSearch.finds("ポケモン", "ポケ"));

        table();
        eq("[]", find(""));
        eq("[]", find("  "));
        // the title first: a title that starts with the words, then one that has them, then a row whose text has them
        eq("[Upscaler, Tester settings]", find("upscaler"));
        eq("[Frame rate cap, Dynamic resolution, Overlay]", find("frame rate"));
        eq("[Keys]", find("prod.keys"));   // what it does
        eq("[Console language, Console mode, Consoles to show, All consoles on Home, Installed consoles, Open on All consoles, Files each console reads, Tap a game to play it, Keys, Firmware, Time of day, Users, Miis, App language]", find("console"));   // a title first, then the section Console, then what the rows do (3DECKER-NX: Consoles to show; Open on All consoles; Files each console reads; Tap a game to play it, whose help names All consoles (a1ce0bbbb); App language, whose help names Console language; Show the Home tour, whose help names the consoles)
        eq("[Console language, App language, Help chat]", find("language"));   // 3DECKER-NX: App language; Help chat, whose help (c259b8b60) says the page opens "in the app's language"
        eq("[GPU driver, Graphics driver notice, Readiness check, Graphics self-test, Tutorial with pictures, ADB control (debug)]", find("driver"));   // PEANUTS: Smooth Experience's part (a title)
        eq("[Free up space, Load NSP / XCI directly, Storage, Installed consoles]", find("space"));
        eq("[Miis, amiibo, amiibo pictures, Firmware]", find("mii"));   // the firmware brings the Mii parts; amiibo has the letters too
        eq("[Upscaler]", find("sgsr"));   // its default
        eq("[]", find("nothing like this"));
        eq("[Controllers]", find("RUMBLE controller"));   // rumble lives on the Controllers page
        eq("[Controllers]", find("button mapping"));

        // 3DECKER-NX: Help by what the player needs: what moved inside another row, or to another section, is still found
        eq("[Getting started]", find("home tour"));
        eq("[Does my game work?]", find("compatibility"));
        eq("[A game fails or runs slow]", find("runs slow"));
        eq("[I come from Peanuts]", find("peanuts packs"));
        eq("[Achievements (RetroAchievements)]", find("retroachievements"));
        for (String t : new String[] {"Readiness check", "Graphics self-test", "Getting started", "Questions and answers", "Share log", "Files each console reads", "Check my game files",
                "Does my game work?", "Request a game", "Report from another emulator", "Ask the developer", "Give us your opinion", "Share 3decker-NX", "Suggest an improvement",
                "Help chat", "Achievements (RetroAchievements)", "Samsung tips", "Tutorial with pictures"})
            eq(t, find(t).get(0));

        // 3DECKER-NX: with or without accents, from the first letters
        List<String> es = java.util.Arrays.asList("Usar n\u00facleos r\u00e1pidos", "Vibra\u00e7\u00e3o");
        for (String q : new String[] {"nucleos", "N\u00daCLEOS", "usar nuc", "rapidos"}) eq("[0]", SettingsSearch.find(es, es, q));
        eq("[1]", SettingsSearch.find(es, es, "vibracao"));

        System.out.println("ok " + n);
    }
}
