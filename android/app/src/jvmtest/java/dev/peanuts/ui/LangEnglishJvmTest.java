package dev.peanuts.ui;

import java.nio.file.*;
import java.util.*;

/** English as players read it (english.tsv): the code's build becomes prepare, whole lines and lines made of parts; every other English text stays as it is */
public class LangEnglishJvmTest {
    public static void main(String[] a) throws Exception {
        Map<String, String> m = new HashMap<>();
        for (String l : Files.readAllLines(Paths.get(a[0]))) {
            if (l.startsWith("#")) continue;
            int t = l.indexOf('\t');
            m.put(Lang.unescape(l.substring(0, t)), Lang.unescape(l.substring(t + 1)));
        }
        eq(Lang.text("Build all", m), "Prepare all");
        eq(Lang.text("The build goes on if you leave the app.", m), "Preparing goes on if you leave the app.");
        eq(Lang.text("Zelda builds now, and 3 games wait.", m), "Zelda is being prepared now, and 3 games wait.");
        eq(Lang.text("Building Zelda stopped", m), "Preparing Zelda stopped");
        eq(Lang.text("Folders\nBuild log", m), "Folders\nPreparation log");
        for (String have : new String[] {"You have 2.1.8", "You have 2.1.8, a beta"})   // the update page, before and after the download (UpdatePage.facts)
            for (String said : new String[] {". 9 MB from GitHub", ". The new version is downloaded"})
                eq(Lang.text(have + said + ". Games, builds, saves, mods and settings stay.", m), have + said + ". Games, prepared games, saves, mods and settings stay.");
        for (String s : new String[] {"Build", "Rebuild", "Built", "Build anyway", "Ready", "Settings", "Folder: /a", "Mario Kart 8 Deluxe", "Captain Toad builds a house", "28 Dec 01:37"}) eq(Lang.text(s, m), null);
        for (String v : m.values()) if (!v.contains("{}")) eq(Lang.text(v, m), null);   // a text shown is walked again at each layout: it must not change twice
        System.out.println("ok");
    }

    private static void eq(String got, String want) { if (!Objects.equals(got, want)) throw new AssertionError(got + " != " + want); }
}
